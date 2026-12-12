# Altech Air / Air heat pump support: fork notes

What this fork adds on top of upstream, to control an Altech air-to-air heat pump (ALTHRCU800 control box +
ALTHRSQ800WRF zone thermostats) through a Salus UG800 gateway. State as of 2026-12-10.

## Since 0.9.26b1: review fixes from the upstream PRs

- Follower zones offer only `Off` and the master's mode (only `Off` while the master is off), as in the Altech app.
- Turning a zone on resumes the last mode Home Assistant saw it in; a follower resumes in the master's mode. Nothing
  is guessed: after a restart, turn the master on by choosing a mode. Choosing a mode on an off zone writes only the
  mode.
- Fan only and dry show the `fan` and `drying` actions.
- A holiday temperature needs a holiday mode.
- Damper min / max writes are checked against the angles written since the last poll, so two quick writes cannot cross.
- Upstream's MiniTRV refresh interval number (#80) is included.
- Action names and descriptions are translated (en, ca), the raw control box write included.

## Since 0.9.25: aligned with upstream, contributed back

Both forks now merge `Jordi-14`'s latest master (integration 0.9.13b3, client 0.9.0b2: MiniTRV recovery, HA 2026.12
compatibility, his own Altech SQ800 support) and the reviewed `altech-air-heatpump` branches, opened upstream as
[salus-it600-client#47](https://github.com/Jordi-14/salus-it600-client/pull/47) and
[homeassistant_salus#83](https://github.com/Jordi-14/homeassistant_salus/pull/83). What changed for this installation:

- The Altech checks use upstream's `is_altech_model`; the thermostat is no longer classified as an FC600.
- Off is still `SystemMode 0` (the second commit of each PR). A zone switched off now also reports the `Off` preset,
  and picking another preset turns it back on in heat.
- The control box is detected by `ALTHRCU` only: before, every zone thermostat was also taken for a control box and
  got stray "on/off switch disabled", "device error code" and signal sensors, which can be deleted.
- Holiday input is validated (naive dates, 5-35 °C), and selecting Away alone raises an error pointing to
  `salus.set_holiday`.
- Fork only: `salus.write_control_box_property` stays, now administrators only, behind the gateway lock and timeout,
  and limited to `Set*` fields.

The tables below describe the fork's history up to 0.9.24.

| Repo | Fork point (upstream) | Fork commits |
|---|---|---|
| `HA-Salus` (integration) | `230900b`, release 0.9.12 with client 0.8.0 | `30615f4` → `072d013` |
| `salus-it600-client` (client library) | `dd17ce2`, release client 0.8.0 | `56f9bf5` → `69c6e3f` |

The integration installs the client straight from the fork:
`salus-it600-client @ git+https://github.com/NicolasJOnGithub/salus-it600-client@master` (`manifest.json`).
The integration is renamed "Salus iT600 (NJU)" and is at version 0.9.26b1. The client reports upstream's `0.9.0b2`.

## The hardware, as the gateway sees it

- **ALTHRSQ800WRF zone thermostats.** One per zone, one of them is the *master* (`sComm.HVACMaster = 1`).
  They report the same blocks as an FC600 fan coil (`sTherS`, `sComm`, `sFanS`), so the client parses them through the
  FC600 path, with Altech-specific tweaks:
  - `sTherS.SystemMode`: `0` off, `3` cool, `4` heat, `7` fan only, `8` dry (`1` auto, from the shared enum).
  - `sComm.HoldType`: the setpoint schedule, as on FC600 (`0` follow schedule, `1` temporary hold,
    `2` permanent hold, `7` standby, `10` eco).
- **ALTHRCU800 control box.** No `sIT600TH` / `sTherS` / `sOnOffS` block: it reports `sCtrBox` (`MasterMode`,
  `MasterFan`, `MasterEUID`, `HeatPumpRunningTime`), `sIntCtr` (`RunningStatus`, `ErrorStatus`) and `sComm`.
  It also exposes one extra endpoint per zone (damper), carrying `sComm.ZoneOutputPercentage` / `DamMaxP`,
  and a `sBindS.BindingList1` pointing to the thermostat bound to that zone.

## Client changes (`salus-it600-client`)

| Commit | What |
|---|---|
| `56f9bf5` Add ControlBox support like ALTHRCU800 | New `parsers/control_box.py`: detects the box (`is_control_box_summary`) and exposes read-only sensors. The gateway refreshes it, keeps its `data` envelope in `_control_boxes`, and gets an experimental `write_control_box_property(device_id, section, prop, value)` limited to `sCtrBox` / `sIntCtr` / `sComm`. |
| `5ad4159` rename | Sensor naming in the control box parser. |
| `e5f2ace` send command to thermometer | `ALTHRSQ800` is treated as a fan coil (`is_fan_coil_model`), so it is both parsed and written as an FC600. Adds `is_alth_thermostat_model`. |
| `481aa2d` more sensors for controlbox | Zone (damper) endpoints: `is_control_box_zone_summary`, `parse_control_box_zone_sensor_devices` (output %, damper min and max angles in °: `DamMinP` / `DamMaxP` are 0-90°, not percentages), named after the bound thermostat decoded from `BindingList1`. Master thermostat name, RSSI. |
| `c47785d` fix: wrong default mode | `SystemMode 0` is read as **off** for Altech (FC600 would read it as heat), and `off` is offered. Mode writes go through a new `_set_alth_system_mode` (heat/cool/auto). The `Off` preset writes `SetSystemMode 0` instead of HoldType standby, like the Altech app. In this version, `_set_alth_system_mode` first switched `HoldType` to permanent hold when the thermostat followed its schedule ("the Altech app refuses mode changes while the schedule is active"). |
| `e4b480d` update gateway to try getting around programmation mode | Adds `FAN_ONLY = 7` / `DRY = 8` and the HVAC modes `fan_only` / `dry`. `_set_alth_system_mode` now writes **only** `sTherS.SetSystemMode`: the forced switch to permanent hold is gone, so the hold type is left alone. Adds `tests/test_althrsq800.py` (off parsing, mode list, mode writes that leave HoldType alone, `Off` preset). **Kept**; only the next commit was reverted. |
| `9b43c40` try: climate schedule switch | Reverted by `69c6e3f`. See below. |

Sensors exposed for the control box: master mode (primary entity, creates the HA device), master fan, running status,
zone output, plus diagnostics: running time, error status, on/off switch disabled, device error code,
master thermostat, signal strength. Values are raw gateway numbers: no mapping to labels yet.

## Integration changes (`HA-Salus`)

| Commit | What |
|---|---|
| `30615f4` Update for ALTHRCU800 | `write_control_box_property` HA service (`services.yaml`, registered in `__init__.py`): finds the loaded entry whose gateway knows the UniID, writes, then refreshes. Altech HVAC modes in `_climate_state.py`. |
| `eb8d53b`, `f857e74`, `b7964ad` | Point the requirement to the client fork, rename to "(NJU)", version bumps. |
| `33ae564` fix missing modes | `_effective_hvac_mode` passes `fan_only` / `dry` through (they were collapsed into heat/cool/off before). |
| `0592b17` try: climate schedule switch | Reverted by `072d013`. See below. |

What you get in HA today for an ALTHRSQ800: a `climate` entity with modes
**off / heat / cool / fan_only / dry**, target temperature, fan mode, and FC600 presets
(Follow Schedule / Permanent Hold / Eco / Off). The client also offers `auto`, but the integration's
`_build_hvac_modes` leaves it out for Altech.

## The schedule ("programmation") attempt, and why it showed nothing

There are two different schedules, worth keeping apart:

1. **Setpoint schedule**: already supported. It is `sComm.HoldType = 0`, exposed as the `Follow Schedule` preset.
2. **Mode schedule** on the master thermostat: it changes `SystemMode` (heat/cool/off...) at set times. The note in
   `_set_alth_system_mode` points out that it can override a mode set from HA. This is the one the reverted commits
   tried to expose as a switch.

The reverted commits added `ClimateDevice.schedule_enabled` (read from `sTimeH.ModeScheduleEnable`), a
`set_climate_schedule_enabled` gateway method, and a `SalusClimateScheduleSwitch` created only for devices where
`schedule_enabled is not None`. Nothing appeared, for these reasons:

1. **The value was never parsed for Altech thermostats.** `_parse_schedule_enabled` was wired into
   `_parse_sq610_climate_device` and `_parse_it600th_climate_device`, but ALTHRSQ800 goes through
   `_parse_fan_coil_climate_device`. `schedule_enabled` stayed `None`, so the switch was filtered out and never created.
2. **The write would have crashed.** `set_climate_schedule_enabled` reads `device.device_type` and `device.endpoint`,
   which `ClimateDevice` does not have (an `AttributeError` on first toggle). It also bypassed `_write_device`, which
   the other climate writes use to build the `data` envelope.

The field itself was right. Two captures of the master thermostat (`active.json` / `inactif.json`, pushed temporarily
at the root of the client repo, since removed) differ in one value only: `sTimeH.ModeScheduleEnable` (`1` active, `0` inactive).
`sTimeH.ModeScheduleStatus` stayed `1` in both. The block also carries the schedules themselves (`Schedule1..7`,
`DailyModeSchedule1..7`, `MonthlyModeSchedule`, `ScheduleType`), not decoded.

### Mode schedule switch (current implementation, not committed yet)

- **Client.** `ClimateDevice.schedule_enabled` is parsed in `_parse_fan_coil_climate_device` by
  `_alth_mode_schedule_enabled`: Altech only, master only (`sComm.HVACMaster == 1`), from
  `sTimeH.ModeScheduleEnable`. It stays `None` on the other zones or when the block is missing.
  `IT600Gateway.set_climate_schedule_enabled(device_id, enabled)` writes
  `{"sTimeH": {"SetModeScheduleEnable": 0|1}}` through `_write_device`, and refuses a device whose
  `schedule_enabled` is `None`. Tests are in `tests/test_althrsq800.py`.
- **Integration.** `SalusModeScheduleSwitch` in `switch.py` ("Mode schedule", config category, `mdi:calendar-clock`),
  created only for climate devices where `schedule_enabled is not None`, which means the master only. It is attached
  to the thermostat device. Translations are in `strings.json`, `translations/en.json` and `translations/ca.json`.
  Tests are in `tests/test_switch.py`.
- **Write field name is an assumption.** Every other write uses a `Set` prefix (`HoldType` → `SetHoldType`), so
  `SetModeScheduleEnable` is used. If toggling from HA does nothing, try `ModeScheduleEnable` as the write key.

## Other things to know

- **Humidity and battery.** Each ALTHRSQ800 reports `sHumiS.MeasuredValue_x100` (humidity × 100) and
  `sPowerS.BatteryRemaining` (%). Only the `deviceid` detail carries them, not the `readall` summary.
- **Battery alarm.** "Battery problem" binary sensor per thermostat, on when `sPowerS.ErrorPowerSLowBattery` or
  `ErrorBatteryAlarmState_d` is non-zero.
- **Optimum start.** "Optimum start" switch per thermostat, from `sComm.OptimizeStart`, written as
  `SetOptimizeStart` (assumed from the `Set` prefix convention, as for the mode schedule).
- **Holiday.** Scheduling a holiday in the Altech app writes nothing holiday-related to the thermostats: the
  app sends it when the holiday starts, to every zone. In effect, each thermostat has `sComm.HoldType = 3`,
  `sTimeH.TimeHoldEnable = 1` and `sTimeH.TimeHold` = `08ffffff` + start `YYYYMMDDhhmmss` + an empty 14-`f` slot +
  end + empty slots (120 characters, local time), then applies `HolidaySysMode` / `HolidayHeatingSetpoint` (mode
  off: frost setpoint, 4.5 °C). `HolidayActive` stays `0`. Exposed as the **Away** preset with `holiday_start` /
  `holiday_end` attributes. `salus.set_holiday` writes `SetHolidaySysMode` / `SetHolidayHeating|CoolingSetpoint`
  (optional), `SetTimeHold`, `SetTimeHoldEnable 1`, `SetHoldType 3`, starting now; `salus.cancel_holiday` (or
  Follow Schedule) writes `SetTimeHoldEnable 0`, `SetHoldType 0`. Write keys assumed from the `Set` convention.
- **Optimum stop and temperature offset.** "Optimum stop" switch from `sComm.OptimizeStop` (written as
  `SetOptimizeStop`), "Temperature offset" number from `sTherS.TempCalibration_x10` (tenths of °C, written as
  `SetTempCalibration_x10`, -3.0 to 3.0 °C). Write keys assumed from the `Set` convention.
- **Damper angles.** Per zone, a `number` entity (disabled by default) writes `sComm.SetDamMinP` / `SetDamMaxP` to the
  zone's control box endpoint (0-90°, min ≤ max). Write keys assumed from the `Set` convention.
- **Control box values not decoded yet.** `sIntCtr.RunningStatus` keeps bit 4 on; bits 0-1 are a slow-changing
  state (0-3); the byte from bit 8 moves smoothly between 4 and 16, like a measured value, but does not follow the time
  of day. `sCtrBox.HeatPumpRunningTime` is not a counter: it went `15030100` → `15020101` → `15010101` over two days.
- **No static pressure.** A full dump of the control box (every block, every endpoint) has no pressure field.
  It is an installer setting of the indoor unit, which the box does not relay: `sIntCtr` is the box's Modbus link to
  the heat pump and only carries status (`RunningStatus`, raw, likely a bit field) and errors.
- **Control box on/off is still unknown.** The field that switches the heat pump on and off has not been identified
  yet. `write_control_box_property` is there to experiment with it. Change one value at a time, and check the result
  in the Altech app.
- **Client updates.** The client stays at `0.8.0` while the integration requires the fork's git `master`. Bumping the
  integration version is enough for HA to pick up the latest client.
- **Lint.** `gateway.py` still imports `PRESET_FOLLOW_SCHEDULE`, unused since `e4b480d` removed the forced permanent
  hold.
- **Mode changes vs the schedule.** `c47785d` noted that the Altech app refuses mode changes while the schedule is
  active. Since `e4b480d`, HA writes the mode without touching the hold type. If a mode set from HA gets reverted, the
  mode schedule on the master is the likely cause.
- **Zones follow the master.** When the Altech app turns the master on, it sets both `sTherS.SystemMode` and
  `sComm.ManualSysMode` on the master, and the other zones switch to the same mode. Writing only `SetSystemMode`
  changed the master alone. Since client `b05142b`, a mode change on the master (`hvac_master`, from
  `sComm.HVACMaster == 1`) also writes `sComm.SetManualSysMode`. The write key is assumed from the `Set` prefix
  convention. `scripts/dump_altech.py` (client repo, read-only) saves every block of every Altech thermostat and control box endpoint; run it before and after a change in the Altech app to find the field it writes.
- **Tests.** Client: `tests/test_althrsq800.py` passes. 22 floor-heating tests fail with or without the fork changes.
  Integration: all pass except `test_release_licensing.py`, which also fails without the fork changes.
