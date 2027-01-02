# Walk2World Engine V3.0 Alpha — 40-Scenario Synthetic Multi-Room Validation

**Date**: 2027-01-02  
**Suite**: `src/evaluation/multi_room_suite.py` (seed `20270102`)  
**Result**: **`40 / 40 PASSED`** (CPU-only deterministic synthetic fixtures — **NOT** real-world multi-room accuracy claims!)

## Full Scenario Matrix

1. Two aligned rectangular rooms — PASS
2. Bedroom connected to bathroom — PASS
3. Kitchen connected to corridor — PASS
4. L-shaped corridor — PASS
5. Three-room house — PASS
6. Four-room house with GLB export — PASS
7. Multiple shared walls (2×2 grid) — PASS
8. Multiple doors on one wall — PASS
9. Revisited bedroom (no duplicate room) — PASS
10. Circular walkthrough loop closure — PASS
11. Incorrect loop closure rejected *(negative)* — PASS
12. Repeated similar rooms aliasing rejected *(negative)* — PASS
13. Missing camera window stays disconnected *(negative)* — PASS
14. Weak overlap rejected *(negative)* — PASS
15. No overlap rejected *(negative)* — PASS
16. Scale drift Sim(3) recovery — PASS
17. Rotation drift Sim(3) recovery — PASS
18. Translation drift recovery (large offset) — PASS
19. Noisy correspondences (`2.5 cm` sigma) — PASS
20. Outlier correspondences (`30%` gross outliers) — PASS
21. Furniture visible through doorway merged — PASS
22. Two separate similar chairs kept distinct *(negative)* — PASS
23. Closed doorway blocks traversal *(negative)* — PASS
24. Blocked corridor reported without deleting furniture — PASS
25. Disconnected capture segments preserved — PASS
26. Wrong doorway normal association rejected *(negative)* — PASS
27. Shared wall with opposite normals reconciled — PASS
28. Open-plan room archway connection — PASS
29. Interrupted reconstruction and resume — PASS
30. Corrupted intermediate cache recovery — PASS
31. Multiple room revisits detected — PASS
32. Nearly collinear camera trajectory rejected *(negative)* — PASS
33. Partially observed doorway confidence lowered — PASS
34. Very narrow valid doorway (`0.62 m`) — PASS
35. Ambiguous wardrobe doorway blocked *(negative)* — PASS
36. Missing room textures greybox fallback export — PASS
37. Global GLB export and reimport fidelity — PASS
38. Cross-room object editing provenance intact — PASS
39. Navigation through connected rooms — PASS
40. Navigation rejection through solid wall *(negative)* — PASS

Full machine-readable per-scenario inputs, expected results, actual metrics, tolerances, runtimes, and reasons: `outputs/engine_v3_0_alpha_20270102/synthetic_40_scenarios/synthetic_40_scenarios_report.json`.
