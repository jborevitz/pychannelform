# SLGA soil data for the Avonside four-tile block

Soil and Landscape Grid of Australia (SLGA) v2, clipped to the four-tile LiDAR block
around 845 Avonside and committed here so the hydrology work is reproducible without
a TERN account.

## Licence — this directory is NOT MIT

The code in this repository is MIT. **The data in this directory is not.** It is
redistributed under the **Creative Commons Attribution Licence (CC BY)** under which
TERN and CSIRO release the SLGA. You may share and adapt it provided you give
appropriate credit, cite the scientific publications describing the methods, and link
to the Soil and Landscape Grid of Australia homepage.

If you use these files, cite the SLGA, not this repository:

> Soil and Landscape Grid of Australia, Terrestrial Ecosystem Research Network (TERN)
> and CSIRO. https://esoil.io/TERNLandscapes/Public/Pages/SLGA/index.html

Per-attribute citations and the conditions of use are in the CSIRO Data Access Portal
metadata record for each product, and in the TERN portal records.

*Caveat on the licence:* the current SLGA pages state CC BY. One legacy CSIRO page
(`clw.csiro.au/aclep/tern`) still says CC BY-NC. If you intend commercial use, check
the DAP record for the specific product rather than relying on this note.

**TERN's own disclaimer applies and matters here:** SLGA is a first approximation from
digital soil mapping, the products may contain errors and artefacts, and TERN
explicitly advises that *for farm or catchment scale studies, more detailed soil
information may be available from local soil survey agencies*. At 90 m these layers
are ~30x coarser than the 3 m terrain they are used with.

## What is here

| file | what |
|---|---|
| `avonside_slga_4tile.csv` | tidy table, 3,696 rows (one per 90 m pixel) x 46 columns: `lon`, `lat`, and 44 layers |
| `avonside_slga_4tile.npz` | the same 44 layers as 56 x 66 arrays, plus `_shape`, `_transform`, `_crs`, `_bbox` |
| `avonside_slga_soc_4tile.npz` | organic carbon (`SOC`), added 2026-11-30: three products x six depths x expected value and 5th/95th percentiles (54 layers), percent by mass |
| `avonside_slga_cfg_4tile.npz` | coarse fragments (`CFG`) class probabilities and dominant class for 0-5, 5-15, 15-30 cm, plus rock-outcrop probability, added 2026-11-30 |

**Grid.** EPSG:4326, 56 rows x 66 columns, pixel 0.00083333 deg (3 arc-seconds, ~90 m).
Bounding box lon 148.69049 to 148.74589, lat -36.46222 to -36.41553 — the four
Berridale 2018 LiDAR tiles (MGA55 E 652000-656000, N 5964000-5968000) plus a 0.005 deg
pad. Values are the SLGA **expected value (EV)** surface; the 5th and 95th percentile
layers were not pulled.

## Layers

Six standard GlobalSoilMap depth slices, named `<ATT>_<from>_<to>` in **millimetres**:
`000_005`, `005_015`, `015_030`, `030_060`, `060_100`, `100_200`.

| attribute | layers | units | what it is |
|---|---|---|---|
| `SND`, `SLT`, `CLY` | 6 each | % | sand, silt, clay fractions — they sum to 100 at every pixel |
| `BDW` | 6 | g/cm3 | bulk density of the whole soil |
| `DUL` | 6 | % v/v | drained upper limit — **field capacity** |
| `L15` | 6 | % v/v | water content at 15 bar — **wilting point** |
| `AWC` | 6 | % v/v | available water capacity, equals `DUL - L15` |
| `DES` | 1 (`000_200`) | m | depth of soil |
| `DER` | 1 (`000_999`) | m | depth to rock (depth of regolith) |

## How it was fetched

Windowed reads of the national cloud-optimised GeoTIFFs on the TERN datastore:

```
https://data.tern.org.au/model-derived/slga/NationalMaps/SoilAndLandscapeGrid/<ATT>/<ver>/
```

Filenames are resolved from the public directory listing rather than hardcoded,
because each attribute is published on its own release date. Pixel reads need a
per-user TERN API key sent as an `x-api-key` header (free, from
`account.tern.org.au`); directory listings are public.

**Two traps worth knowing:**

1. **`DUL` and `L15` live under `/v1/`, not `/v2/`.** Their `v2` directories exist and
   are *empty*, so a client that hardcodes `/v2/` resolves no filename and fails
   silently. `SOC` is a third layout again, split into `30m/` and `90m/`.
2. **`DUL`, `L15` and `AWC` are `uint16`.** `src.read(masked=True).filled(np.nan)`
   raises on them — cast to float32 first, then apply `src.nodatavals`.

## Summary over this window

Sandy soil on shallow regolith. Topsoil (0-5 cm) is 69-81% sand, 10-17% silt, 8-17%
clay. Across the 113 ha modelling catchment: bulk density 1.31 g/cm3, porosity 0.46,
AWC 110 mm over a 1 m profile but only 38 mm over 0.3 m.

The notable pair is **depth of soil 0.53 m against depth to rock 1.68 m** — about
1.16 m of weathered material below the mapped soil, which is where a subsoil store
lives and where deeper-rooted trees must be working.

## Organic carbon and rock, added 2026-11-30

Both were pulled over the same window for the soil-water work. Like everything else
here they are modelled national layers with no soil sample on the property behind them.

### Organic carbon (`avonside_slga_soc_4tile.npz`)

Keys are `<product>_SOC_<from>_<to>_<stat>` with `stat` one of `EV`, `05`, `95`:

| product | grid | source path on TERN |
|---|---|---|
| `v2_90m` | 56 x 66, identical to the other layers | `SOC/90m/v2/` (2022) |
| `v1_30m` | 168 x 198, 1 arc-second, nests 3 x 3 on the 90 m grid | `SOC/30m/v1/` (2022) |
| `v1_90m_2014` | 56 x 66 | `SOC/90m/v1/` (2014, legacy) |

Each product's `_<product>_transform` and `_<product>_shape` are stored alongside.
Licence in the file metadata: CC BY 4.0.

**Organic carbon is the only SLGA attribute published at 30 m.** Every other attribute,
checked by opening one file per directory, is 3 arc-seconds. Here the 30 m surface adds
little: 6% of its variance over the block lies inside 90 m cells.

Title medians (46.8 ha), 30 m product, with the 90 m clay and bulk density:

| depth | carbon (% mass) | bulk density | clay (%) | carbon : clay |
|---|---|---|---|---|
| 0-5 cm | 3.61 | 1.27 | 11 | 1:3 |
| 5-15 cm | 2.55 | 1.34 | 12 | 1:5 |
| 15-30 cm | 1.45 | 1.48 | 15 | 1:10 |
| 30-60 cm | 0.67 | 1.55 | 19 | 1:30 |
| 60-100 cm | 0.46 | 1.57 | 21 | 1:43 |
| 100-200 cm | 0.44 | 1.57 | 23 | 1:51 |

SLGA's own 5th-95th percentile bounds are very wide (0.38-10.2% at 0-5 cm for the 90 m
product), so treat these as a level, not a measurement. Merged over the top 30 cm by
mass the title median is 2.1% carbon at a carbon-to-clay ratio of 1:6.

![Carbon by depth](../../docs/avonside_soc_depth_water.png)

*Rows: carbon by mass, organic matter by volume (assuming organic matter = 1.724 x
carbon at particle density 1.3 g/cm3), and carbon-to-clay ratio. Faded cells are where
the layer starts below SLGA's modelled soil depth.*

### Coarse fragments (`avonside_slga_cfg_4tile.npz`)

SLGA publishes rock as **class probabilities, not a fraction**: keys
`CFG_<from>_<to>_PClass1..6` and `CFG_<from>_<to>_Dominant_Class` for the top three
depth slices only, on the 56 x 66 grid, plus `ROCK` (rock-outcrop probability). Classes
follow the Australian Soil and Land Survey Field Handbook: 1 very few (<2%), 2 few
(2-10%), 3 common (10-20%), 4 many (20-50%), 5 abundant (50-90%), 6 very abundant
(>90%). The file metadata misprints class 3 as "2-20%".

`expected_rock_fraction_0_30` in the file is **derived here**, not an SLGA layer: the
probability-weighted class midpoints (0.01, 0.06, 0.15, 0.35, 0.70, 0.95), thickness
weighted over 0-30 cm. Over the 4 x 4 km block it spans only 5.0-13.2% (median 9.4%);
on the title 5.8-12.4%. The dominant class is "few" on 96% of the block at 15-30 cm and
the rock-outcrop probability is 0 on the title, so the product has almost no contrast
at this scale.

![Rock fraction](../../docs/avonside_slga_rock_fraction.png)

**Path traps, continuing the list above:** `CFG` lives under `/CFG/v1/` with
`..._CF_Probability_Class<n>.tif` and `..._Dominant_Class.tif` names (the dominant-class
file is `uint16` with nodata 65535), and `SOC` under `SOC/90m/v2/`, `SOC/30m/v1/` and
`SOC/90m/v1/`. A client that assumes `/<ATT>/v2/` with six depths and three statistics
resolves neither.
