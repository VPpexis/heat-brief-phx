# Heat Brief PHX

A planner-facing heat decision brief for Central Phoenix that turns cached heat, environmental, and land-cover observations into a one-page brief for community heat advocates and planners.

## Language

**Heat Brief**:
A decision brief for one **AOI** across one or more **Study Dates** that shows where heat was most severe and how the **Sites** within the AOI compare.
_Avoid_: Dashboard, heat report (reserve "report" for the FortyGuard Heat Intelligence report)

**AOI**:
The Central Phoenix area covered by a **Heat Brief** — a ~53 km² rectangle spanning Phoenix Sky Harbor International Airport, the Arizona State Capitol, and Enchanted Island Amusement Park at Encanto Park, bounded west -112.1032, east -112.0008, south 33.42885, north 33.47899.
_Avoid_: Study area, bounding box, region, neighborhood

**Site**:
A named point location inside the **AOI** evaluated individually. There are three Sites: Phoenix Sky Harbor International Airport (airport), the Arizona State Capitol (capitol), and Enchanted Island Amusement Park (amusement park).
_Avoid_: POI, parcel, location, stop

**Study Date**:
A single calendar day, in Phoenix local time (MST, UTC−7), on which a heat observation in a **Heat Brief** is taken. v2 covers three Study Dates — 2023-09-20, 2024-09-20, and 2025-09-20 — with 2025-09-20 as the primary date for Sites and the Heat Intelligence Report.
_Avoid_: Target date, timestamp, date range

**Snapshot**:
The single-hour temperature layer over the **AOI** at 14:00 local time on a **Study Date**.
_Avoid_: Current temperature, live heatmap, temperature map

**Exceedance**:
For a tile, the total number of hours on a **Study Date** during which temperature is strictly above 35 °C (95 °F).
_Avoid_: Degree-hours, degree-days, threshold count, persistence

**Heat Severity Score**:
A relative 0–100 index for a tile in the **AOI** on a single **Study Date**: the equal-weight mean of the tile's percentile ranks on **Snapshot** temperature and **Exceedance** within that date's tiles. It measures heat exposure only — never vulnerability or health risk — and is comparable only within the same AOI and Study Date.
_Avoid_: Heat Risk Score, risk score, danger index, vulnerability score

**Heat Severity Band**:
One of four relative bands of **Heat Severity Score** within an **AOI** and **Study Date**: Low (<25), Moderate (25–<50), High (50–<75), Extreme (≥75).
_Avoid_: Risk level, category, priority level

**Heat Zone**:
One of four groups of tiles on a **Study Date** that share similar **Snapshot** temperature and **Exceedance**, labelled from cluster centroids: Hot & Persistent, Hot & Brief, Cooler & Persistent, Cooler & Brief.
_Avoid_: Microclimate zone, climate zone, heat island

**Heat Intelligence Report**:
The FortyGuard-generated PDF report anchored at the centroid of the highest-**Heat Severity Score** tile of the primary **Study Date** (2025-09-20); used as narrative context in a **Heat Brief** and never as a scoring input.
_Avoid_: Heat Brief, evaluation report, PDF report
