# ReliefGrid — 3.5-Minute Hackathon Demo Script

1. **0:00–0:25 — Normal Operations & Map Orientation**
   - Open `http://localhost:3000`. Note the persistent `SIMULATION: not for real emergency use` banner and the Guided Demo caption bar.
   - Show the 6 Guwahati relief camps (~8,000 people), 3 warehouses (Pandu with boat jetty), 4 regional suppliers, and 10 vehicles (trucks + boats).

2. **0:25–0:50 — One-Click Flood Surge**
   - Click **Run Flood Simulation**.
   - At `T+4m`, the Weather Monitoring Agent detects intensifying monsoon rainfall and rising Brahmaputra river levels and raises a de-duplicated Weather Alert.

3. **0:50–1:30 — Multi-Agent Collaboration & Medical Kit Shortage**
   - At `T+8m`, Stage 2 flood zones expand and submerge low-lying roads.
   - Watch the **AI Agent Activity Feed**: Weather → Route → Supply → Allocation → Vehicle → Coordination.
   - Point out that `medical_kit` is short across all warehouses, triggering an automatic `ReplenishmentOrder` from a regional supplier, and **North Bank Char Camp** (road access cut off) is automatically served by **Brahmaputra Rescue Boat**.

4. **1:30–2:00 — "Why this camp?" & Safe Detour Routing**
   - Open **Allocation (`/allocation`)** to show that **Panbazar Riverfront Camp** ranks #1 ahead of the larger Jalukbari camp due to severity and medical cases, with stacked factor contributions (`S, P, U, M, G, D`).
   - Click any active delivery on the Command Center to highlight its green safe route and blue dashed alternative route.

5. **2:00–2:40 — Mid-Route Road Failure & Live Reroute**
   - At `T+22m`, the VIP Road–Narengi culvert collapses while trucks are `EN_ROUTE`.
   - Route Optimisation re-evaluates active deliveries and reroutes trucks around the blocked edge in real time (or test manually on `/map` by clicking any road and pressing **Report Road Blocked**).

6. **2:40–3:10 — Replenishment Arrival & Second Wave**
   - At `T+36m`, the supplier replenishment convoy arrives, crediting warehouse inventory and triggering the final dispatch wave.

7. **3:10–3:30 — After-Action Summary**
   - Open **Summary (`/summary`)** to inspect people reached, 24h coverage, items delivered, live reroutes executed, remaining unmet needs, and export JSON / Print Report.
