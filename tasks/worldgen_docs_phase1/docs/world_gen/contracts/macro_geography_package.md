# DATA CONTRACT — MACRO GEOGRAPHY PACKAGE

## Root contract

```json
{
  "macroSeed": 0,
  "version": "phase1-v1",
  "worldBounds": {
    "width": 0,
    "height": 0
  },
  "plates": [],
  "continents": [],
  "seaRegions": [],
  "mountainSystems": [],
  "volcanicZones": [],
  "riverBasins": [],
  "climateBands": [],
  "reliefRegions": [],
  "archipelagoRegions": [],
  "coastalOpportunityMap": [],
  "chokepoints": [],
  "macroRoutes": [],
  "isolatedZones": [],
  "strategicRegions": [],
  "debugArtifacts": {},
  "validationReport": {}
}
```

## Required keys
- `macroSeed`
- `version`
- `plates`
- `continents`
- `seaRegions`
- `mountainSystems`
- `volcanicZones`
- `riverBasins`
- `climateBands`
- `reliefRegions`
- `archipelagoRegions`
- `chokepoints`
- `macroRoutes`
- `strategicRegions`
- `validationReport`

## Optional but recommended
- `worldBounds`
- `coastalOpportunityMap`
- `isolatedZones`
- `environmentalCoverage`
- `regionalArchipelago`
- `isolatedInlandWater`
- `marineRouteGeometry`, `marineGeometryVersion` and `marineRouteSurvey`
- `plateContactProvenance`
- `continentalCrust`
- `debugArtifacts`

## Physical outputs
- `plates`
- `continents`
- `seaRegions`
- `mountainSystems`
- `volcanicZones`
- `riverBasins`
- `climateBands`
- `reliefRegions`

## Strategic outputs
- `archipelagoRegions`
- `coastalOpportunityMap`
- `chokepoints`
- `macroRoutes`
- `isolatedZones`
- `strategicRegions`

## Semantic constraints
1. `plates.length >= 1`
2. `continents.length >= 2`
3. `seaRegions.length >= 1`
4. `mountainSystems.length >= 1`
5. `riverBasins.length >= 1`
6. `climateBands.length >= 1`
7. `reliefRegions.length >= 1`
8. `archipelagoRegions.length >= 1`
9. `chokepoints.length >= 1`
10. `macroRoutes.length >= 1`
11. `strategicRegions.length >= 1`
12. validation report must always exist even on failed generation.

## Contract note
The root package now carries both physical outputs and strategic outputs in the same flat `MacroGeographyPackage`.

`continents[]` is a physical summary layer. `ContinentRecord` should link into upstream physical records such as `plates`, `reliefRegions`, and `climateBands`, while strategic interpretation stays in downstream macro analyzers and handoff layers.

`seaRegions[]` is also a physical summary layer. `SeaRegionRecord` should describe basin type, preliminary navigability, and climate-band references, while route, rivalry, and other strategic marine semantics stay in downstream analyzers and handoff outputs.

`mountainSystems[]` is a physical summary layer. `MountainSystemRecord` should link into upstream `plates` and `reliefRegions` while exposing only uplift/ridge descriptors, without encoding downstream climate effects or traversal logic inside the root contract.

`volcanicZones[]` is a physical summary layer. `VolcanicZoneRecord` should classify source origin such as `arc`, `hotspot`, or `fissure` and link into upstream `plates`, `reliefRegions`, and optional `mountainSystems`, without encoding resource or gameplay semantics inside the root contract.

`riverBasins[]` is a physical summary layer. `RiverBasinRecord` should link into upstream `reliefRegions`, optional `climateBands`, optional source `mountainSystems`, and optional terminal `seaRegions`, without encoding river routing or local gameplay semantics inside the root contract. During hydrology-stage output, climate references may remain empty until the later climate blend step; final package validation may still require climate completeness when that phase is implemented.

`climateBands[]` is a physical summary layer. A land-backed `ClimateBandRecord` links into upstream `reliefRegions` and optional `seaRegions` and exposes normalized thermal, moisture and seasonality descriptors. When a sea has no resolvable published climate band, generation may publish a sea-scoped `measured_marine` record. Its ID is `climate_marine_<seaRegionId>`. It has one reciprocal sea reference, empty relief references and zero land coverage.

`marineSource` on that record carries `model: wet_cluster_climate_v1`, `seaRegionId`, `cellRuns`, `cellCount` and `meanStorm`. The builder queries the authoritative basin cluster and keeps its wet cells on the final signed surface. It averages the canonical normalized temperature, wetness, seasonality and storm fields over that footprint. Sorted, non-overlapping `[startCellIndex, length]` runs are row-bounded and validated against the final land mask. The intake validates references and the wet footprint, while measurement of the original fields is a builder responsibility. Existing land-backed records and packages without this optional scope retain their prior contract.

`reliefRegions[]` is a physical summary layer. `ReliefRegionRecord` should classify large landform families such as `mountain`, `plateau`, `plain`, `basin`, or `coast` and link into upstream `plates`, optional `continents`, and optional `seaRegions`, without encoding extracted terrain cells or local biome props inside the root contract.

`environmentalCoverage` version `1` records intersections of the final land mask with the exported relief, climate and watershed footprints. Each of `reliefRegions`, `climateBands` and `riverBasins` maps the corresponding exported IDs to a nonnegative integer `landCellCount`. Climate bands may have zero land coverage. A relief entry can carry `climateBandCells` and `riverBasinCells`. A climate entry can carry `riverBasinCells`. The maps count only positive intersections. Their counts fit within the source and target land areas, and an absent intersection map describes an empty measured intersection. Earlier roots may omit the whole block. Generation uses the same physical sources in normal and diagnostic runs.

Optional `environmentalCoverage.localWater` version `1` publishes the terminal branches routed on the final signed surface. `branches[]` have stable `drainage_outlet_<cell>` IDs, receiver cells or an unresolved land depression, exact contributing cell counts and measured intersections with the legacy river basins and relief records. Every branch can be linked to more than one record, and every represented carrier conserves its measured area across the branches.

`routingModel: steepest_connected_descent` chooses the highest downhill slope. It allows a diagonal land step only through connected land and when the diagonal through the local bilinear patch descends throughout. Water receivers are cardinal shore contacts at water level. The geometric land path used for access still uses cardinal steps.

`inputPotential` sums the upstream wetness index times sample area. `lowInputPotential` attenuates the source at each sample by its seasonality index and is a sensitivity bound. An inland depression may record its first edge spill elevation and `storageSpace` under that sill, in normalized elevation times macro-cell area. Water already above sea level, lake levels, infiltration, potability and permeability require further sources. `reliefRegions` summarizes local source cells and reachable land. A source is a confluence of at least two positive feeder flows or a depression with both input and sill space. Access follows cardinal dry-land steps to the nearest source, preferring lower cumulative ascent among equally short paths. `meanDistance` in macro-cell lengths and `meanAscent` in normalized elevation are null if the carrier cannot reach a source.

`isolatedInlandWater[]`, when present, preserves a closed one-cell drainage receiver with no cardinal water edge. Each row links the flood-fill `sourceBasinId`, the final signed-water `cellIndex` and the catchment IDs of its measured drainage outlets. `waterClimate` and `shoreClimate` sample the canonical normalized climate fields at the basin and its four cardinal banks. These samples are independent of regional climate-band assignment. The cells remain part of the signed surface and drainage inventory.

### Physical route evidence and contact provenance

Legacy foundation exports using `marineGeometryVersion: 1` remain supported. In this format, `marineRouteGeometry` retains the ordered water legs of each sampled route with the adjacent landfalls in macro-cell indexes. Assembly verifies the legs against the source graph and the final signed surface. `marineRouteSurvey.weatherByRoute` carries `cellVisits`, `stormMean`, `referenceStormMean` and `seasonalityMean` on their model scales. `referenceStormMean` summarizes the water regions actually traversed. The survey checksum verifies consistency at intake. Earlier roots may lack this versioned evidence.

New foundation exports use the stitched marine route format `2`. It retains each ordered marine leg as exact `vertices`, water and land anchors and measured `travelMacroCells`. The term `vertex` refers to an address below the macro grid size for cells outside the regional window or to a regional index plus that grid size inside the window. The regional grid defines the seam and coordinate scale. Travel is measured between verified adjacent vertices, including the seam. The weather survey integrates the aligned climate fields along physical segment midpoints using segment length. The regional raster, macro land mask and route weather are bound to the survey. A coarse footprint used for regional association or an outage never serves as path geometry. See the [physical verification](../../../../../docs/context/FOUNDATION_SUBMARINE_CAUSAL_RECONCILIATION.md#c2a-от-физической-поверхности-к-морским-путям).

Phase 1 uses `observed_plate_faces_v1` as the contact provenance policy for independent C3 geology. It records the original proximity count, observed shared-face count, inferred contacts without a shared face, omitted shared faces, and selected contact interpretation. When the sets agree it retains the proximity mechanism. Otherwise it uses the actual shared-face classification with the same plate seeds, motion and deformation kernels. The former `bounded_relief_support_v1` policy retains its own version and supports verified legacy packages.

The new-world default `worldgen-v1-causal-streams` changes the Phase 0 stream addresses. Like historical `worldgen-v1-c3`, it selects those observed contacts, bounded volcanism before water placement, and the model-native independent water inventory. `worldgen-v1-legacy` selects the historical pipeline. These identifiers belong to the foundation result and phase errors. `MacroGeographyPackage.version` continues to identify the package schema.

The opt-in foundation experiment `worldgen-v1-06a-finite-contact` retains the C3 observed contact policy and water model. Its `plateContactProvenance.comparison.deformation` must be `finite_shared_face_load_v1`. The source is the tangent span of projected shared raster faces. Load is integrated over that finite span before relief and water placement. The marker is absent on C3 and Legacy. A mismatch at the foundation boundary is an integrity failure. No change to package schema version, admission thresholds or saved worlds is implied.

In C3, continental records follow final signed-surface connectivity when marine abrasion changes the correspondence between inherited bodies and final components meeting the existing continental area rule. Their consumers rebuild relief-region associations and downstream geographic records from those identities. Regional terrain still takes its physical inputs and land carriers from the inherited surface pipeline. The optional `geographyAdmission.continentalTopologyTransition` diagnostic records the final source field and the inherited and projected component areas outside the Phase 1 package schema.

`macroRoutes[].through` inserts a measured island passage or coastal inlet by its first crossing along the sampled route when that crossing is on the water path and the corresponding corridor closure raises total route cost or blocks that route. A water leg can be physically disconnected while the full route still has an alternative through another port. The waypoint sequence states the measured dependence. It supplies no calendar or navigation rule for a particular vessel.

Current foundation admission also requires a published chokepoint linked to an island passage or coastal inlet actually measured on the water network. When sampled routes provide no such location, the inlet survey can examine existing unsampled port-to-port lanes. It uses the same signed shores, width bound and closure test, with all port cells open and the affected water terminals disconnected. A passage observed only on these lanes has no sampled-route or corridor reference. The end-to-end generator reports the measured chokepoint IDs and missing geography requirements in `geographyAdmission`, outside the package and handoff. Rejected candidates keep the original seed.

`plateContactProvenance.selectionPolicy` identifies the rule used by the requested version. The contact model and its evidence describe surface formation. Continental composition is recorded separately in `continentalCrust`.

### Continental material carrier

`continentalCrust` version 1 is an additive Phase 1 source. New foundation generation requires the carrier. Packages predating it can omit the field. `inherited_crust_endmembers_v1` retains the typed continental and oceanic plate-seed IDs and coordinates before relief. Mixed plate seeds contribute no pure endmember. At each cell, let `dC` and `dO` be Euclidean distances to the nearest respective endmembers. Continental affinity is `dO / (dC + dO)`, with equal distances transitional and a single available endmember fully supporting its material. Absent endmembers of both kinds give neutral affinity. Values above one half have continental support. The affinity is a dimensionless spatial proxy and does not specify thickness, composition measurements, uplift, or a geological date.

`landRuns` encodes the final signed surface's positive cells as ordered, nonoverlapping [start, length] pairs within rows. `bodies` measures each cardinal component meeting the existing continent-area minimum. `anchorCell` is its lowest index. `landCells`, `continentalCells`, `largestContinentalPatchCells` and `meanContinentalAffinity` retain independent measurements. Assembly takes the mask from the final signed raster. Validation reconstructs the material field and body evidence from the declared sources and mask. Two continental candidates must correspond to two distinct components. C3 measures the approved connected-support fraction of 0.5 on the final raster. Expanded eligibility is reported separately from strict export. Enforcement is queued for 05-E2.

### Regional archipelago

`regionalArchipelago` version `1` is a prehistorical refinement of an existing `ArchipelagoRegionRecord`. It includes the parent ID, source hotspot, macro-island identities, namespace-derived regional seed, crop origin in macro cells and grid subdivision. Height and depth use the same normalized sea-level datum as `finalRelativeElevationField`. Footprint area and shoreline length use macro-cell units.

Each `islandRecords` entry is a connected land component. Its ID uses its highest grid anchor in world coordinates. The record includes the anchor and centroid, footprint runs `[rowMajorStart, length]`, shoreline land/water pairs, area, elevation range, mean slope, nearshore depth and physical provenance. The water network publishes a representative landfall where open water is present and paths using cardinal water neighbors on the same refined grid. Links have measured length and depths. The largest connected component and several minimum-area counts are diagnostics of physical capacity.

`elevationRaster` is the row-major regional surface. `encoding` is `float32-le-base64` and `samplesBase64` contains four little-endian IEEE 754 bytes per grid sample. A positive sample is land. Zero and negative samples denote water at or below sea level. The sample index is shared with footprint runs, coastline edges and paths. `decodeRegionalElevation(regionalArchipelago)` returns the original signed raster as a `Float32Array`. Earlier regional records may omit the raster. Newly generated records include it in the canonical Phase 1 package without requiring a debug export.

For new exports, `sourcePeaks` and `sourceVents` are canonical physical source records, not debug-only evidence. Vent records retain parent peak cell, world coordinates, effective rise and radius. Island vent references resolve to these records. `summary.areaSensitivity[].largestConnectedEligibleCount` counts the largest number of area-eligible landfalls in one actual water-network component; transit through smaller physical islands is allowed. The area thresholds remain sensitivity diagnostics, not a gameplay size or vessel capability policy. A raster-backed island must be one complete connected land component, have its entire true shoreline, and match measured elevation, slope, centroid, anchor and depths. Legacy records may omit the additive source/capacity fields, but new foundation exports require them.

The regional surface keeps shared macro samples and protects macro land and water continuity. Sub-resolution volcanic uplift uses local permeability maxima on the source plume and a volume budget derived from resolved uplift. Fracture and shore erosion affect the low-relief margin. If emergence joins inherited bodies, the regional model retains higher terrain first and restores inherited depths only at newly raised cells that would complete a land connection. A diagnostic process attempt reports the count as `restoredSeparationCells`. If constraints remain, the bounded source attenuation path is still available. The inherited raster, change mechanisms and vent positions remain available in the spatial debug bundle. Historical phases may use the physical records as carriers. Thirty roles, expedition order and playability remain separate decisions. Earlier Phase 1 packages may omit this versioned block.

An island generated through fault uplift has newly raised land. If fault displacement or erosion separates preexisting land, the generated `fault_fragment` or `erosional_fragment` record includes `physicalOrigin.restoredSeparationPath`. The path begins in the island, crosses drowned cells of the named mechanism and reaches a distinct component of the current land mask. Every intermediate sample was above the inherited sea level. A shoreline change without a severed connection does not qualify as fragmentation. When either mechanism independently supplies such a path, the shorter path determines the primary recorded mechanism, with fault displacement first on ties.

`islandEnvironment.records[]` may carry the access summary as `waterAccess`, plus seasonal input and spill measurements on the island's own `catchments[]`. Area uses the squared regional subdivision and distance uses the linear subdivision. Routing and storage use regional heights and a land path cannot connect separate islands. The macro and regional measurements use the same routing rules on their respective surfaces.

For reachable land, `meanSourceFlow` and `meanSourceLowFlow` describe the actual downstream accumulation at the nearest source, averaged over the land served by each source. These differ from precipitation received directly in the record's footprint. The route distances, route ascent and low-flow sensitivity stay separate.

`waterDelivery` gives p50, p90 and maximum distance and ascent on the measured dry paths to water, and unshielded distance when measured. Distance is in macro-cell lengths, ascent is in normalized elevation. `shelteredWaterAccess` measures the same source and access variables over the exact sheltered subset of the regional grid. Shelter is geometric upwind support. Quantiles are null without reachable land.

`physicalSetting` gives per-island ranges of temperature, cold load, wetness, storm pressure and seasonality. The thermal estimate applies a provisional linear response to the signed height change from the inherited regional surface, using the elevation and cold-load weights of the macro temperature envelope. The wetness, storm and seasonality ranges sample the inherited macro fields. Terrain shelter is the maximum rising slope in the local upwind direction within one macro cell, aggregated over the island. The transport fields identify the real open-water landfall, count measured marine links and measure the inland path and ascent back to the landfall. A missing landfall gives null route statistics. These quantities describe physical prerequisites in independent units.

A volcanic satellite records the `primaryRegionalVentId` attributed to the most newly raised cells. `parentPeakCell` resolves to that vent's parent. An inherited island keeps the peak of its macro island. Older geographic records can lack a primary vent reference.

Optional `continuityEvidence` rows extend a measured `restoredSeparationPath` for fault and erosion fragments. Both current land ends must have positive inherited elevation. The interior becomes dry when the same cutting process is removed cell by cell, with other inputs held fixed. The record keeps inherited elevations, restored interior elevations, and the distinct present-day target component's `otherLandAnchorCell`. `otherIslandId` resolves when the target is also published as a regional island. An edge-truncated land body can retain a spatial anchor. These are structural traces of formation and local ablations. A physical timeline would also require a dated or ordered transition contract. Independently emerged bodies require no bridge witness.

`archipelagoRegions[]` may blend physical morphology summary with strategic-significance references. They may point to shaping `seaRegions[]` / `climateBands[]` and to already-derived route/chokepoint/strategic-region context, but they must not encode downstream island histories directly inside the root package.

`chokepoints[]` is a strategic structural layer. `ChokepointRecord` should describe narrow straits, island-chain locks, or other macro bottlenecks through control/dependency/sensitivity descriptors and adjacency refs, without encoding derived route metrics or local traversal gameplay rules inside the root contract.

`macroRoutes[]` is a strategic structural layer. `MacroRouteRecord` should describe high-level corridors through endpoint refs, ordered intermediate refs, and normalized cost/fragility/redundancy descriptors, without encoding built route graphs or island traversal runtime semantics inside the root contract.

Strategic trade-belt synthesis resolves a corridor's `sourceCoastalNodeIds` against the measured landfalls in `coastalAccessTopology.ports`. Legacy references to exceptional coast records can still resolve through `exceptionalCoastalNodes`. The exceptional-node rollup for mainland cores retains its own source. Measured port access contributes to the existing trade-belt rules through the linked corridor. Disputed-region support and the chokepoint-usefulness rule retain their observed closure and strategic-candidate inputs.

`strategicRegions[]` is a strategic structural layer. `StrategicRegionRecord` should summarize high-level region roles and normalized value balance through `valueMix`, `stabilityScore`, and `expansionPressure`, without embedding historical interpretation or named-polity meaning inside the root contract.

`debugArtifacts`, when present, should stay UI-free and contract-safe. `debugArtifacts.physicalWorldDebugBundle` is the canonical container for Phase 1 debug exports such as seed artifacts, field snapshots, graph snapshots, summaries, intermediate outputs, and validation-facing artifacts. Inside `fieldSnapshots`, canonical `fieldSnapshot` payloads may use `snapshotType: "scalarHeatmap"` for renderer-agnostic `ScalarField` exports or `snapshotType: "directionalVectors"` for renderer-agnostic `DirectionalField` exports. These field exports are discoverable through the UI-free `fieldDebugRegistry`; the registry must not become a dev panel or gameplay dependency. Relief/elevation debug snapshots may expose elevation, land/water, cleanup, and relief-region type-mask views through the same registry format without constructing a full bundle. This bundle is optional and must not become a downstream gameplay dependency.

`validationReport` is the official final validation contract for Phase 1. It should expose normalized scores, diagnostics, and selective reroll recommendations, but it must not execute orchestration decisions by itself.

### Regional island environment (additive V1)
`regionalArchipelago.islandEnvironment` records the physical climate baseline for each island, measured by bilinear sampling of macro temperature, cold load, wetness, storm and seasonality fields. These are normalized signals, not a resolved local climate simulation. Nearest macro samples bind only to actual canonical climate-band IDs; missing coverage is counted explicitly. Strictly downhill drainage on each complete island's signed raster partitions its land into outlets, with ocean, inland-water and unresolved depression receivers. Runoff potential is wetness multiplied by macro-cell area, not fresh-water volume, storage, or potability. No mainland watershed is copied to an island. New foundation exports require one record per island; earlier packages may omit the block.

### Author-confirmed V1 geography policy (2026-11-28)

Strict foundation export requires at least one mountain system, a measured maritime chokepoint, an actual archipelago and the other structural requirements. The approved hybrid contact mechanisms remain available under the versioned contact policies. [Author direction](../../../../../docs/context/WORLDGEN_V1_GEOGRAPHY_AND_ISLAND_SCALE.md).

### Author direction after 05-D

The expanded geography check measures continent-sized bodies and their independently modeled crust support. Island sizes follow the inherited physical surface. A strict replay uses exactly the requested seed. World selection belongs to the separately queued orchestration work. [Direction](../../../../../docs/context/WORLDGEN_CAUSAL_ISLAND_SCALE_AND_ADMISSION.md).

### Approved calibration (2026-11-29)

At least two disconnected final dry-land bodies meeting existing minimum area (819 at 256×128), each with a single connected modeled continental-support patch covering >=50% of its land cells. Current material support classification q>0.5, transitional q=0.5; document changes if model evolves. Island eligibility >=0.25 macro-cell area, real open-water landfall, dry 2×2 and >=1 cardinal interior cell at subdivision 8; >=30 distinct qualifying bodies in one measured marine component, retain smaller transit bodies. The material response acts on the bed before the water datum is solved. The above measurements are downstream diagnostics in C3. [Approved calibration](../../../../../docs/context/WORLDGEN_APPROVED_GEOGRAPHY_CALIBRATION.md).

## Causal surface and crust evidence

WorldGen uses a shared signed surface. The initial bed samples are expressed below a model reference plane in normalized units. The macro relief composition consumes those samples. The independently typed crust sites supply a continuous material affinity before assembly of the pre-water bed. The existing contact hybrid supplies deformation independently of the affinity. The material response redistributes relative elevation between neighbors across the grid, with zero net displacement over the bed. The datum and resolved volcanic uplift act on the resulting surface. Marine and regional processing inherit it, and final hydrology, climate, and connectivity consume the resulting physical fields. Intermediate states carry no geological dates.

A new foundation export carries `continentalCrust.reliefResponse`. Version 1 uses model `material_dependent_bed_relaxation_v1` and records the initial bed seed, Float64 fingerprints for the initial, deformed, and material-resolved surfaces, and the maximum normalized displacement. The assembly verifies the sampled initial bed, recomputes the response from the authoritative affinity and bed, and checks the inherited pre-marine signed surface at its existing quantization. Legacy `phase1-v1` readers accept packages predating this optional nested field. Affinity, final land runs, continental body areas, and the largest connected crust patch remain separate fields. Admission measurements do not supply input to the response.

## Physical source of regional marine abrasion

Wave lowering requires a wet ocean sample among the enclosing macro cell's corners. The signed macro bed fixes the shared land/water samples, and the seafloor form distinguishes ocean from enclosed inland water. Low terrain without that ocean input receives zero marine abrasion. New spatial diagnostics expose `beforeWaveElevation` after local volcanic and fault input and `proposedWaveLowering` before interscale constraints are applied. The final signed raster is the physical authority for surface and habitat measurements. The diagnostics express model transitions with no elapsed time or sediment budget.

The foundation constructs the regional surface from the inherited physical inputs before selecting routes on the stitched water grid. A route closure changes the navigation survey while the regional raster stays fixed. [C2a verification](../../../../../docs/context/FOUNDATION_SUBMARINE_CAUSAL_RECONCILIATION.md).

## Independent geology and water datum in C3

C3 fixes tectonic contacts and the bed before deriving shorelines. The sea-level diagnostic `waterDatum` carries the reference basin source and its seed draw, curvature, reference depth, equivalent depth and solved datum. It records separate open and enclosed accommodation before and after volcanic uplift. Volcanic rise uses the inherited plate drift and bounded uplift and can stay submerged. The normalized level is solved on the volcanic bed. The reported sum uses equal macro-cell areas. Later coastal changes are measured against the fixed datum and retain their volume residual. The `waterDatum` diagnostic is available on the Phase 1 sea-level model. The adopted inventory uses normalized V1 units. Geographic thresholds and game validation remain downstream. A land component touching the world boundary cannot supply a closed regional island footprint. The regional carrier requires an observed parent island group. [C3 evidence](../../../../../docs/context/FOUNDATION_INDEPENDENT_GEOLOGY_AND_WATER_DATUM.md).

In C3 a regional passage witness uses signed `shoreVertices` and exact `restrictedVertices` on the stitched grid. Its corridor closure and published route order use the same exact addresses. The macro footprint is available for spatial association. Fine sections supplement the macro record only when an active route lane supplies a distinct closure witness. The survey preserves sections already witnessed on separate lanes before evaluating additional sections on the same lane. A lane affected by multiple sections can supply more than one witness if their joint closure adds a detour that exceeds the new section's span beyond the larger individual detour, or removes the connection while both individual detours exist. Individual and joint closures retain water access at the ports. The same closure effect is counted once. [Fixed-surface controls](../../../../../docs/context/FOUNDATION_INDEPENDENT_GEOLOGY_AND_WATER_DATUM.md#последовательные-горловины-и-географический-источник-восстановления).

## 06-A2 experimental provenance

For `worldgen-v1-06a2-ridge-load`, `plateContactProvenance.comparison` requires both `deformation = finite_shared_face_load_v1` and `ridgeLoad = winning_ridge_load_v1`. The latter key is absent in all previous versions. The foundation checks both against the requested version. A mismatch fails integrity. The numerical load is an internal Phase 1 field. C3 remains available by explicit version. Existing package versions and saved instances retain their replay semantics.
