# Floorplan Architectural Specification

This document details the outer boundary shell and interior zone layouts for the PolyNest CAD suite.

```json
{
  "polygons": [
    {
      "id": "outer_shell",
      "role": "boundary",
      "vertices": [
        [0.0, 0.0],
        [100.0, 0.0],
        [100.0, 100.0],
        [0.0, 100.0]
      ]
    },
    {
      "id": "zone_clean",
      "role": "zone",
      "vertices": [
        [10.0, 10.0],
        [40.0, 10.0],
        [40.0, 40.0],
        [10.0, 40.0]
      ]
    },
    {
      "id": "zone_spillover",
      "role": "zone",
      "vertices": [
        [80.0, 80.0],
        [120.0, 80.0],
        [120.0, 120.0],
        [80.0, 120.0]
      ]
    },
    {
      "id": "zone_dup_vertex",
      "role": "zone",
      "vertices": [
        [50.0, 50.0],
        [50.0, 50.0],
        [70.0, 50.0],
        [70.0, 70.0],
        [50.0, 70.0]
      ]
    }
  ]
}
```
