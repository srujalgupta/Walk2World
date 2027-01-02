# Walk2World Engine V3.0 Alpha 3 — Visual Validation & Camera Framing Fix

## 1. Root Cause of Alpha 2 Wall-Dominated Interior Shots

In Alpha 2, `jumpToRoomTarget()` placed the camera at the room center looking straight `-Z` (`03_video_derived_room01_interior.png`, `04_video_derived_room02_interior.png`), staring into blank walls and missing furniture/doorways.

## 2. Scored Interior Viewpoint Selection (`viewer/house.mjs::selectBestInteriorViewpoint`)

- Samples interior grid positions staying collision-free from walls and furniture.
- Scores sightlines targeting **room-owned** furniture & connected doorways (`owner_room_id === roomId` — fixed in `5ba3dfa` so cameras never aim through walls at adjacent-room furniture!).
- Maximizes sightline distance & wall clearance while rejecting wall-dominated close-ups.

Offline Playwright verification screenshots & exact camera/target/entity metadata are saved in `outputs/engine_v3_0_alpha3_20270102/house_studio_alpha3_playwright.json` and `verified_screenshots/`.
