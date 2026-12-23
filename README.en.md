# Energy scheduler (Home Assistant) – `hu_energia_utemezo`

*Magyarul: [README.md](README.md)*

Plans when an EV should charge, when a home battery should charge or discharge, and when a shiftable appliance (dishwasher, dryer, water heater) should run. Prices come from the price-curve sensor of [Rezsikövető](https://github.com/Gyuszko55/ha-energia-elszamolas-hu) (Hungarian utility tracker), solar surplus from its surplus sensor. The UI is in Hungarian and English.

**Runs in shadow mode by default:** it plans and explains, but **switches nothing**. Real switching is enabled per device with the **Control** switch: switch / input_boolean or button; for an EV the charging current (number / input_number, A) is a separate field and on/off still goes through the switch. It only turns off what it turned on itself; after a manual intervention it leaves the device alone until the deadline. After switching on it runs at least 5 minutes, after switching off it stays off at least 5 minutes (the limit still comes first), and the switch has 2 minutes to report back; a failed switch-off is retried three times. With three phases and per-phase meters the limit is checked per phase; with solar, a grid-import sensor lets it see partial coverage. Water heaters can have a comfort minimum. Since 0.5.0 a run not started by the scheduler (manually or by the appliance's own timer) is shown among the schedules with start time, current power, consumption and cost so far; give the device a power sensor for this (above 20 W counts as running, pauses under 15 minutes do not end the run), otherwise the switch state and rated power are used. Since 0.5.1 every run is kept in a run log (start, end, energy, peak power, cost, who started it), shown with a monthly summary; when a power sensor is set, past runs are backfilled from the recorder (detailed history to the minute, older hourly statistics to the hour, up to 400 days). Without a price curve a device with a deadline runs in the earliest quarters; others are left alone.

## Features

- **Cheapest quarter-hours before the deadline** (time-of-use or 15-minute dynamic prices).
- **Main-breaker limit** (phases × amps × 230 V): now with the measured house load, later with the configured base load. The EV charger is throttled (min 6 A); non-modulating loads wait.
- **Water heater** (0.3): demand from water temperature, tank volume and target (÷ COP), hysteresis, weekly legionella cycle (default 65 °C).
- **Solar surplus**, counted at the feed-in price, allocated once per quarter-hour.
- **Now** override per device; **Why?** sensor with a plain-language explanation.
- Service `hu_energia_utemezo.terv` (response only): every device's plan by quarter-hour.

Order every minute: protection limit → user constraint (Now, deadline) → solar surplus → cheapest quarters → wait.

## Installation

HACS → *Custom repositories* → `https://github.com/Gyuszko55/hu-energia-utemezo`, type *Integration* → download → restart → *Settings → Devices & services → Add integration → Energia-ütemező*.

## "Ház és rezsi" card

The integration also ships and loads a dashboard card (Hungarian UI, since 0.4.0, nothing extra to install) that shows the scheduler, Rezsikövető and your thermostats on one screen. It has a visual editor and works without any options. See [kartya/README.md](kartya/README.md).

<img src="kartya/kepek/szeles.png" width="640" alt="Ház és rezsi card (sample data)">

**Solar simulation (1.5.0):** without solar panels, the *Napelem és energiatároló* tile opens a "what if" simulator: from size, orientation, tilt, battery, export and costs it calculates production, self-sufficiency, savings and payback with the house meter's hourly consumption over the past year (with battery and size variants). It uses a built-in Hungarian irradiation table and the location from Home Assistant – no external service. Also available as a service: `hu_energia_utemezo.napelem_szimulacio`.

## Safety

New devices start with **Control off**. Only automate appliances that resume / start on their own after power returns. Do not put life-safety or frost-protection loads (fridge, freezer, circulation pump) under its control. The software limit does **not** replace a properly sized circuit breaker. Since 0.5.4, if a limit is set and the house or a phase meter returns no number or has not reported for the configured time (default 10 min), no new device is started until it comes back; switches in `unknown` / `unavailable` state are never toggled. 0.6.0 adds optional per-phase current sensors (more accurate than power for breaker protection), a safety margin (%), one-minute spike tolerance (≤120 %: running devices stay, nothing new starts), a *Status* diagnostic sensor and config-entry diagnostics. 0.7.0: per-device importance (1–5), urgency ordering, and joint optimisation across several orders (least unmet demand per importance level, then cheapest), compared with the greedy plan in the Status sensor. 0.8.0: hourly base-load profile from the house meter, optional PV forecast (Solcast / Open-Meteo Solar Forecast) for future surplus, and economic battery discharge (only above recharge price ÷ round-trip efficiency + wear). 1.4.0: learning from forecast errors (solar only lowered, load profile only raised), long-term economics (Yearly savings sensor, monthly archive). 1.3.0: experimental exact MILP planner for comparison (does not control), per-device flexibility and cost per start (fewer on/off cycles), oracle tests. 1.2.0: forward-looking battery strategy with a 24-hour SOC forecast, forecast-vs-actual tracking (solar, base load), weekday/weekend load profile. 1.1.0: generic power setpoint (W, kW, A or %) and minimum power for any device, separate battery discharge power and charge/discharge efficiency, Energy balance sensor (solar, battery, grid, house). 1.0.1: per-phase overload ratio fix, central input validation, forecast freshness, property-based tests. 1.0.0: config-entry migration (writes the defaults of new settings), integration tests in a real test Home Assistant (oldest supported 2025.9 and latest) in CI. 0.9.0: savings per run vs the day's average price, planned vs actual cost, daily/monthly summaries, *Monthly cost* per device and *Monthly savings* sensors; card 1.10.0 shows status, optimisation and savings.

## License

MIT
