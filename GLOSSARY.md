# Heat Brief PHX

A planner-facing heat decision brief for a single Phoenix neighborhood that turns heat, environmental, and land-cover observations into a one-page brief for community heat advocates and planners.

## Language

**Heat Brief**:
A decision brief for one **AOI** on one **Study Date** that shows where heat is most severe and how the **Sites** within the AOI compare.
_Avoid_: Dashboard, heat report (reserve "report" for the FortyGuard Heat Intelligence report)

**AOI**:
The Central City South area of Phoenix that a **Heat Brief** covers — a ~1.9 km² rectangle bounded west -112.0925, east -112.0728, south 33.4320, north 33.4415.
_Avoid_: Study area, bounding box, region, neighborhood

**Site**:
A named point location inside the **AOI** evaluated individually — a school, a park, or a transit stop. There are three Sites: Bethune Elementary (school), Matthew Henson Park / Vernell Coleman Recreation Center (park), and Buckeye/Central Avenue station (transit).
_Avoid_: POI, parcel, location, stop

**Reference Point**:
A named location shown on the map for spatial context but not evaluated as a **Site**: 7th Avenue & Buckeye Road bus hub.
_Avoid_: Site, stop, POI

**Study Date**:
The single calendar day, in Phoenix local time (MST, UTC−7), on which every heat observation in a **Heat Brief** is taken: 2025-09-20.
_Avoid_: Target date, timestamp, date range

**Snapshot**:
The single-hour temperature layer over the **AOI** at 14:00 local time on the **Study Date**.
_Avoid_: Current temperature, live heatmap, temperature map

**Exceedance**:
For a tile, the total number of hours on the **Study Date** during which temperature is strictly above 35 °C (95 °F).
_Avoid_: Degree-hours, degree-days, threshold count, persistence

**Heat Severity Score**:
A relative 0–100 index for a tile in the **AOI** on the **Study Date**: the equal-weight mean of the tile's percentile ranks on **Snapshot** temperature and **Exceedance**. It measures heat exposure only — never vulnerability or health risk — and is comparable only within the same AOI and Study Date.
_Avoid_: Heat Risk Score, risk score, danger index, vulnerability score

**Heat Severity Band**:
One of four relative bands of **Heat Severity Score** within an **AOI**: Low (<25), Moderate (25–<50), High (50–<75), Extreme (≥75).
_Avoid_: Risk level, category, priority level

**Heat Zone**:
One of four groups of tiles that share similar **Snapshot** temperature and **Exceedance**, labelled from cluster centroids: Hot & Persistent, Hot & Brief, Cooler & Persistent, Cooler & Brief.
_Avoid_: Microclimate zone, climate zone, heat island

**Heat Intelligence Report**:
The FortyGuard-generated PDF report anchored at the centroid of the highest-**Heat Severity Score** tile; used as narrative context in a **Heat Brief** and never as a scoring input.
_Avoid_: Heat Brief, evaluation report, PDF report
