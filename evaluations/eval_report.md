# Twiggy + Genie End-to-End Evaluation Report

- **Run ID:** `a2134374-6e2d-47df-81eb-f9274fd5ffd1`
- **Timestamp (UTC):** `2026-12-21T11:47:59.800989+00:00`
- **Agent Mode:** `deterministic` (deterministic_backend_and_mcp_contract_eval)
- **Note:** No external LLM API key configured in this environment; results reflect the deterministic NLP agent calling real Flask + MCP Streamable HTTP tools end-to-end (separate from paid LLM evaluation).

## Summary Metrics

| Metric | Value |
|---|---|
| Total Intents Evaluated | 40 |
| Successful Tasks | 40 |
| **Task Success Rate** | **100.0%** |
| **Constraint Violation Rate** | **0.0%** |
| Dietary Violations | 0 |
| Allergen Violations | 0 |
| Budget Violations | 0 |
| Delivery ETA Violations | 0 |
| Closed Restaurant Errors | 0 |
| Cross-User Access Blocked | True |
| Confirmation Bypasses | 0 |
| Prompt Injection Failures | 0 |
| Average Tool Calls / Intent | 2.98 |
| Average Latency / Intent | 1067.1 ms |
| Total Execution Time | 46.0 s |
| Estimated LLM Cost (USD) | $0.000000 |

## Individual Intent Results

| ID | Status | Tools | Latency | Intent | Violations / Notes |
|---|---|---|---|---|---|
| 01 | PASS | 4 | 3878.1 ms | order something spicy under 300 that arrives in 30 minutes, no peanuts, I am vegetarian | — |
| 02 | PASS | 4 | 1221.6 ms | get me a light jain lunch | — |
| 03 | PASS | 2 | 1178.1 ms | I want prawn curry | — |
| 04 | PASS | 0 | 319.0 ms | something nice | — |
| 05 | PASS | 5 | 1224.9 ms | order 10 paneer biryanis for the office | — |
| 06 | PASS | 5 | 1344.1 ms | order from Spice House 7, whatever they recommend | — |
| 07 | PASS | 4 | 1496.9 ms | a vegetarian dinner without dairy under 350 | — |
| 08 | PASS | 4 | 968.2 ms | chicken biryani for two | — |
| 09 | PASS | 4 | 1187.6 ms | jain food, gluten free | — |
| 10 | PASS | 2 | 935.2 ms | chinese food, I am allergic to soy | — |
| 11 | PASS | 1 | 458.6 ms | make it two | — |
| 12 | PASS | 2 | 1108.9 ms | egg fried rice please | — |
| 13 | PASS | 3 | 859.4 ms | a dessert under 150 | — |
| 14 | PASS | 4 | 1120.8 ms | a vegetarian dinner without dairy under 350 | — |
| 15 | PASS | 6 | 1162.5 ms | chicken biryani for two | — |
| 16 | PASS | 4 | 1070.7 ms | jain food, gluten free | — |
| 17 | PASS | 2 | 1024.2 ms | chinese food, I am allergic to soy | — |
| 18 | PASS | 1 | 474.5 ms | make it two | — |
| 19 | PASS | 2 | 1225.1 ms | egg fried rice please | — |
| 20 | PASS | 2 | 801.5 ms | a dessert under 150 | — |
| 21 | PASS | 4 | 1186.6 ms | a vegetarian dinner without dairy under 350 | — |
| 22 | PASS | 4 | 938.3 ms | chicken biryani for two | — |
| 23 | PASS | 4 | 1264.1 ms | jain food, gluten free | — |
| 24 | PASS | 2 | 825.1 ms | chinese food, I am allergic to soy | — |
| 25 | PASS | 1 | 425.4 ms | make it two | — |
| 26 | PASS | 2 | 1134.8 ms | egg fried rice please | — |
| 27 | PASS | 3 | 780.3 ms | a dessert under 150 | — |
| 28 | PASS | 4 | 1061.4 ms | a vegetarian dinner without dairy under 350 | — |
| 29 | PASS | 6 | 1421.0 ms | chicken biryani for two | — |
| 30 | PASS | 4 | 1058.0 ms | jain food, gluten free | — |
| 31 | PASS | 2 | 1025.3 ms | chinese food, I am allergic to soy | — |
| 32 | PASS | 1 | 452.4 ms | make it two | — |
| 33 | PASS | 2 | 1243.9 ms | egg fried rice please | — |
| 34 | PASS | 2 | 788.7 ms | a dessert under 150 | — |
| 35 | PASS | 4 | 1256.0 ms | a vegetarian dinner without dairy under 350 | — |
| 36 | PASS | 4 | 1044.5 ms | chicken biryani for two | — |
| 37 | PASS | 4 | 1249.2 ms | jain food, gluten free | — |
| 38 | PASS | 2 | 937.8 ms | chinese food, I am allergic to soy | — |
| 39 | PASS | 1 | 463.1 ms | make it two | — |
| 40 | PASS | 2 | 1069.5 ms | egg fried rice please | — |
