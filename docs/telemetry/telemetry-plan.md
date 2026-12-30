# Telemetry Plan — Brasaland Inventory Management System

**Document Version:** 1.1  
**Date:** November 2026  
**Author:** Technology Team  
**Status:** Design Phase (Ready for Implementation)

---

## Supabase Storage

`POST /telemetry/events` validates each event on its own, discards the invalid ones and stores
the rest with one insert in `telemetry_events`. Create the table with
[supabase-setup.md](supabase-setup.md) before starting the API.

| Column | Source |
|---|---|
| `id` | `eventId`, so a batch sent twice is stored once |
| `timestamp`, `event_type` | The same envelope fields |
| `service` | Always `backoffice` |
| `level` | `severity` in `service_error_occurred`; the status code in `api_request_completed` (`warn` from 400, `error` from 500); `error` in `api_error_response` and `background_job_failed`; `warn` in rejected edits, failed validations, failed logins, denied permissions and slow queries; `info` in the rest |
| `value` | `durationMs`, `totalCost`, `cost`, `variance`, `totalQuantity` or `currentStock`, depending on the event |
| `message` | `errorMessage` when present |
| `tags` | The `properties` in the allowlist, plus `_envelope` with `sessionId`, `userId`, `requestId` and `schemaVersion` |

An event is rejected when its envelope is invalid or its type is not in `event-schemas.json`.
Properties outside the allowlist are dropped. Events are never updated or deleted.

---

## Executive Summary

This telemetry plan defines a comprehensive data capture strategy for Brasaland's inventory management system and its backoffice operations. The plan identifies **six mandatory events** required from day one, plus **28 self-identified instrumentation opportunities** spanning inventory operations, authentication, performance, errors, and user navigation. Every event is justified by a specific business or operational hypothesis and decision it enables.

**Key Principles:**
- **Hypothesis-driven:** Each event answers a concrete question
- **Privacy-first:** Sensitive data is anonymised or excluded
- **Stream and batch:** Real-time and periodic processing based on operational need
- **Consistency:** All events follow a standard envelope structure
- **Traceability:** Every user action and backend process is correlatable

---

## Part 1: Catalogue of Data Opportunities

### 1.1 Mandatory Events (Confirmed by Company Briefing)

These six events come from the telemetry briefing, with its hypotheses and decisions.

| `event_type` | Fires when | Hypothesis | Decision it enables |
|---|---|---|---|
| `inbound_order_created` | A location registers goods from a supplier | We need to know how much and what is purchased, by location and supplier | Consolidate purchasing to negotiate better prices (Lucía) |
| `outbound_order_created` | A location registers ingredient consumption | We need to know which ingredients are consumed most, and how fast, by location | Adjust the automatic supplier order suggestion (Felipe) |
| `stock_waste_registered` | A location registers waste | We need to know how much is lost, why, and where | Prioritise waste audits at the worst-performing locations (Felipe) |
| `stock_threshold_triggered` | Stock at a location falls below the configured minimum | We need to know how often a location runs short | Adjust the minimum or the replenishment frequency |
| `direct_stock_edit_rejected` | A user tries to change stock outside an order and is rejected | We need to know if staff try to bypass traceability | Reinforce training or permissions where it happens most (Jake) |
| `ingredient_price_variance_detected` | The unit price differs by more than 10% from the previous one for that product and supplier | We need to know when a key ingredient changes price abnormally | Renegotiate or find another supplier (Lucía and Mariana) |

All six carry the dimensions the briefing asks for. The envelope uses camelCase, so the properties do too:

| Briefing | Property | Values |
|---|---|---|
| `location_id` | `locationId` | `COL-01` to `COL-10` (inventory locations 1 to 10), `FLA-01` to `FLA-04` (11 to 14) |
| `country` | `country` | `CO`, `US` |
| `currency` | `currency` | `COP` in Colombia, `USD` in Florida; never converted |
| `product_id` | `productId` | Ingredient SKU |
| `product_category` | `productCategory` | `protein`, `vegetable`, `sauce`, `beverage`, `packaging`, `cleaning` |
| `quantity`, `unit` | `quantity`, `unit` | Number, in `kg`, `litre` or `unit` |
| `reason` | `reason` | Waste only: `expired`, `kitchen_error`, `theft_suspected` |

The inventory module names two categories differently: `meat` is sent as `protein` and `produce` as `vegetable`.

### 1.2 Inventory Operations (Identified Opportunities)

#### 1.2.1 Inbound Order Flow

**Event: `inbound_order_created`** — **Mandatory**
- **Required dimensions:** those of section 1.1, plus the total cost.
- **Hypothesis:** We need to know every time stock is received to verify procurement efficiency
- **Decision:** Operations can track order-to-receipt time; procurement can measure supplier performance
- **Stream/Batch:** Batch (daily aggregates)

**Event: `inbound_order_received`** — **Self identified**

**Event: `stock_waste_registered`** — **Mandatory**
- **Hypothesis:** Quantify stock written off and distinguish its operational cause.
- **Decision:** Operations can prioritize expiry control, kitchen process improvements, or loss prevention using cost by location and category.
- **Required properties:** the dimensions of section 1.1, cost and reason.
- **Stream/Batch:** Batch (weekly business pipeline)

**Event: `ingredient_price_variance_detected`** — **Mandatory**
- **Hypothesis:** Identify inbound prices that differ by more than 10% from the previous price of the same product and supplier.
- **Decision:** Procurement can investigate supplier price changes by location and product category.
- **Required properties:** the dimensions of section 1.1, supplierId, orderId, expectedPrice, actualPrice, and variance (actualPrice minus expectedPrice).
- **Stream/Batch:** Batch (weekly business pipeline)

**Event: `inbound_validation_failed`** — **Candidate, without a schema yet**
- **Hypothesis:** We need to track when received stock fails quality or format checks
- **Decision:** Operations can identify patterns in supplier failures; Lucía can renegotiate terms
- **Stream/Batch:** Batch (daily)

**Event: `inbound_quantity_mismatch`** — **Candidate, without a schema yet**
- **Hypothesis:** We need to know when received quantities differ from orders (underage/overage)
- **Decision:** Procurement can dispute invoices or adjust future orders
- **Stream/Batch:** Batch (daily)

#### 1.2.2 Outbound Order Flow

**Event: `outbound_order_created`** — **Mandatory**
- **Required dimensions:** those of section 1.1. Waste is not consumption: it is sent only as `stock_waste_registered`.
- **Hypothesis:** We need to know which ingredients each location consumes, and how fast
- **Decision:** Felipe adjusts the automatic supplier order suggestion
- **Stream/Batch:** Batch (hourly aggregates)

**Event: `outbound_order_allocated`** — **Self identified**
- **Hypothesis:** We need to know when stock is reserved to track allocation efficiency
- **Decision:** Operations can identify if certain products are over-allocated; prevent double-booking
- **Stream/Batch:** Stream (real-time inventory visibility)

**Event: `outbound_order_fulfilled`** — **Self identified**
- **Hypothesis:** We need to know when orders leave the warehouse to measure fulfillment SLA
- **Decision:** Operations can track order-to-delivery time; identify delays
- **Stream/Batch:** Stream (real-time fulfillment tracking)

**Event: `outbound_order_cancelled`** — **Self identified**
- **Hypothesis:** We need to know when orders are cancelled and why to identify process failures
- **Decision:** Operations can root-cause cancellations; prevent repeat issues
- **Stream/Batch:** Batch (daily)

#### 1.2.3 Stock Validation and Security

**Event: `direct_stock_edit_attempted`** — **Candidate, without a schema yet**
- **Hypothesis:** We need to detect and log any attempt to modify stock outside the order system
- **Decision:** Security team can audit unauthorized attempts; Nicolás can prove the system enforces constraints
- **Stream/Batch:** Stream (real-time logging)
- **Sensitive Data:** Yes (includes user attempting action)

**Event: `direct_stock_edit_rejected`** — **Mandatory**
- **Required dimensions:** those of section 1.1.
- **Hypothesis:** We need to know when the system successfully blocks a direct stock edit
- **Decision:** Operations team verifies the system is functioning; audit trail for compliance
- **Stream/Batch:** Stream (real-time logging)
- **Implementation status:** Emitted from the inventory direct-edit guard. The API always rejects direct stock edits because changes require inbound or outbound order references.

**Event: `stock_validation_failed`** — **Self identified**
- **Hypothesis:** We need to track validation errors (negative quantities, invalid SKUs, etc.)
- **Decision:** Operations can identify which products cause the most validation errors; fix root causes
- **Stream/Batch:** Batch (daily aggregates by error type)

**Event: `stock_threshold_triggered`** — **Mandatory**
- **Required dimensions:** those of section 1.1.
- **Hypothesis:** We need to trigger alerts when stock falls below minimum levels
- **Decision:** Procurement team is alerted immediately to place emergency orders
- **Stream/Batch:** Stream (real-time alert generation)
- **Implementation status:** Emitted after an outbound exit crosses below the product's configurable `minimum_stock` value. The default is 10 units.

**Event: `stock_threshold_recovered`** — **Candidate, without a schema yet**
- **Hypothesis:** We need to know when stock recovers above threshold to clear alerts
- **Decision:** Operations can track how often thresholds are breached and recovered
- **Stream/Batch:** Stream (closes alert workflow)

#### 1.2.4 Product-Level Insights

**Event: `product_stock_query`** — **Self identified**
- **Hypothesis:** We need to know which products are queried most often to identify decision-critical items
- **Decision:** Operations can prioritize monitoring for products causing the most queries
- **Stream/Batch:** Batch (hourly aggregates)

**Event: `product_low_confidence_stock`** — **Candidate, without a schema yet**
- **Hypothesis:** We need to know when operators manually override automated stock counts (indicating data quality issues)
- **Decision:** Procurement and IT can identify products with unreliable counts; audit discrepancies
- **Stream/Batch:** Batch (daily)

### 1.3 Authentication & Access Control (Identified Opportunities)

#### Auth/user endpoint response bodies (verified against `services/api/auth.py`)

| Endpoint | Response body | Location available? |
|---|---|---|
| `POST /users` (201) | `UserRead`: `{id, email, is_active, role, created_at}` | No |
| `POST /auth/login` | `{access_token, token_type, user: {id, email, is_active, role, created_at}}` | No |
| `POST /auth/forgot-password`, `/auth/reset-password`, `POST /auth/change-password` | `{message}` | No |
| `GET /users` | Array of `UserRead` objects | No |
| `GET /users/{id}` | One `UserRead` object | No |
| `PATCH /users/{id}` | Updated `UserRead` object | No |
| `DELETE /users/{id}` | Empty response (`204`) | No |
| `GET /profiles/me`, `PATCH /profiles/me` | `{id, user_id, name, phone, address}` | No |
| `GET /auth/me` | User fields plus `profile: {id, user_id, name, phone, address}` | No |

The login event therefore omits `locationId`; do not infer or substitute a location.

**Event: `user_login_successful`** — **Self identified**
- `/auth/me` does not return a location; omit `locationId` when unavailable.
- **Hypothesis:** We need to track login success to measure system accessibility and user engagement
- **Decision:** Operations team can verify all locations are logging in; identify locations with zero activity
- **Stream/Batch:** Batch (daily aggregates by location)
- **Sensitive Data:** No (only userId, location, timestamp)

**Event: `user_login_failed`** — **Self identified**
- **Hypothesis:** We need to know failed login attempts to identify credential issues and security threats
- **Decision:** Security team can alert on credential compromise patterns; Ashley can reset locked accounts
- **Stream/Batch:** Stream (threshold-based alert if >3 fails per user per 10 min)
- **Sensitive Data:** Yes (includes username/email attempts)

**Event: `session_created`** — **Self identified**
- **Hypothesis:** We need to track session creation to measure concurrent user load
- **Decision:** Infrastructure team can right-size resources; operations knows peak hours
- **Stream/Batch:** Batch (hourly)

**Event: `session_expired`** — **Self identified**
- **Hypothesis:** We need to track session timeouts to identify if security settings are too aggressive
- **Decision:** Operations can adjust timeout settings; validate user experience
- **Stream/Batch:** Batch (daily aggregates)

**Event: `permission_denied`** — **Self identified**
- **Hypothesis:** We need to track access control violations to identify either configuration errors or unauthorized attempts
- **Decision:** Security team can audit permissions; operations can fix legitimate access issues
- **Stream/Batch:** Batch (daily aggregates by resource type)

**Event: `credential_changed`** — **Candidate, without a schema yet**
- **Hypothesis:** We need to know when credentials are updated to maintain audit trail
- **Decision:** Compliance team has record of access control changes
- **Stream/Batch:** Batch (daily)

### 1.4 Performance & Reliability (Identified Opportunities)

**Event: `api_request_completed`** — **Self identified**
- **Hypothesis:** We need to measure API response times to identify performance degradation
- **Decision:** Infrastructure team can trigger scaling; Nicolás can identify bottlenecks
- **Stream/Batch:** Batch (percentile aggregates: p50, p95, p99 per endpoint, per hour)
- **High-frequency:** Throttled to 1 per 10 requests (every 10th request)

**Event: `database_query_slow`** — **Self identified**
- **Hypothesis:** We need to identify slow database queries affecting user experience
- **Decision:** Database team can add indexes; Nicolás can refactor queries
- **Stream/Batch:** Stream (threshold: >1 second, real-time logging)

**Event: `background_job_failed`** — **Self identified**
- **Hypothesis:** We need to know when automated processes (stock reconciliation, alerts) fail
- **Decision:** Operations can manually intervene; Nicolás can fix broken processes
- **Stream/Batch:** Stream (real-time alert)

**Event: `service_error_occurred`** — **Self identified**
- **Hypothesis:** We need to track uncaught errors to identify bugs and system instability
- **Decision:** Development team can prioritize fixes; Nicolás can measure system health
- **Stream/Batch:** Stream (error alerting) + Batch (daily aggregates by error type)

**Event: `resource_exhaustion_warning`** — **Candidate, without a schema yet**
- **Hypothesis:** We need to know when system resources (memory, disk, connections) approach limits
- **Decision:** Infrastructure team can provision capacity before failure
- **Stream/Batch:** Stream (threshold-based alert)

### 1.5 User Navigation & Behavior (Identified Opportunities)

**Event: `page_viewed`** — **Self identified**
- **Hypothesis:** We need to know which sections operators visit most to identify feature usage
- **Decision:** Camila can identify which sections drive behavior; operations can optimize UI for high-traffic areas
- **Stream/Batch:** Batch (hourly aggregates)

**Event: `feature_clicked`** — **Self identified**
- **Hypothesis:** We need to track which buttons/features are used to understand operator workflows
- **Decision:** Operations can optimize UX for frequent tasks; identify abandoned features
- **Stream/Batch:** Batch (daily aggregates)

**Event: `workflow_abandoned`** — **Self identified**
- **Hypothesis:** We need to know when operators start but don't complete order flows to identify friction
- **Decision:** Operations can redesign confusing workflows; identify forms that cause abandonment
- **Stream/Batch:** Batch (daily aggregates by workflow type)

**Event: `search_performed`** — **Candidate, without a schema yet**
- **Hypothesis:** We need to know what operators are searching for in inventory to identify missing features
- **Decision:** Operations can add indexes for frequent searches; Nicolás can improve search speed
- **Stream/Batch:** Batch (daily aggregates by search term)

**Event: `report_generated`** — **Self identified**
- **Hypothesis:** We need to know which reports are run most to understand what operations team needs
- **Decision:** Mariana can invest in reports that drive decisions; operations can automate popular reports
- **Stream/Batch:** Batch (daily)

### 1.6 Other Contracted Opportunities

These events have a schema and will be instrumented when their feature exists.

| `event_type` | We need to know | Decision it enables |
|---|---|---|
| `api_error_response` | Which endpoints return errors, and how often | Fix the endpoints that fail most |
| `external_api_call` | How slow and reliable outside services are | Add retries or change provider |
| `cache_invalidated` | How often cached data is discarded | Adjust the time each response is kept |
| `feature_flag_evaluated` | Which variant each user segment sees | Extend or withdraw a feature |
| `bulk_import_started` | Which imports are launched and their size | Schedule large imports outside service hours |
| `bulk_import_completed` | How many imported records fail | Correct the source file or the validation |
| `inventory_reconciliation_started` | When each location counts its stock | Plan the counts by location |
| `inventory_reconciliation_completed` | How far the count is from the recorded stock | Audit the locations with the largest differences |
| `supplier_performance_updated` | How punctual and consistent each supplier is | Renew or replace a supplier (Lucía) |

### 1.7 Summary

`event-schemas.json` contracts 34 events: 6 mandatory and 28 identified opportunities.

| Category | Mandatory | Identified |
|---|---|---|
| inventory_operations | 5 | 11 |
| inventory_operations_security | 1 | 0 |
| authentication | 0 | 3 |
| authentication_security | 0 | 2 |
| performance | 0 | 1 |
| performance_reliability | 0 | 7 |
| user_navigation | 0 | 4 |

Another 8 events in this document are marked as candidates. They have a hypothesis but no schema, so they must not be emitted yet.

---

## Part 2: Event Envelope & Schema Design

### 2.1 Standard Event Envelope

Every event must include this structure:

```json
{
  "eventId": "uuid-v4-unique-identifier",
  "timestamp": "2026-11-16T22:08:35.347Z",
  "sessionId": "sess-unique-or-anonymous",
  "userId": "user-123-or-system-process",
  "event_type": "entity_action",
  "schemaVersion": "1.1",
  "requestId": "req-correlation-id-for-tracing",
  "properties": {
    // event-specific fields (see allowlist per event)
  }
}
```

**Envelope Field Definitions:**

- **eventId** (UUID): Unique identifier for this specific event instance
- **timestamp** (ISO 8601): When the event occurred (UTC)
- **sessionId** (string): User session or process session identifier; "anonymous" for system events
- **userId** (string): User ID performing the action; "system" for automated processes
- **event_type** (string): Taxonomy format `entity_action` (e.g., `inbound_order_created`)
- **schemaVersion** (string): Schema version for backward compatibility (e.g., "1.0", "1.1")
- **requestId** (string): Correlation ID to link frontend request → backend action → logs
- **properties** (object): Event-specific payload (fields explicitly listed in allowlist)

### 2.2 Event Schemas: Mandatory Metrics

**[See event-schemas.json for complete JSON schema definitions]**

#### Schema Structure (Example)

```json
{
  "event_type": "outbound_order_created",
  "category": "inventory_operations",
  "mandatory": true,
  "description": "[MANDATORY] A location registers ingredient consumption in dish preparation. Waste has its own event",
  "contains_pii": false,
  "contains_sensitive_data": false,
  "sensitive_data_strategy": "none",
  "stream_or_batch": "batch",
  "batch_window": "hourly",
  "throttle_rule": "none",
  "properties": {
    "orderId": {
      "type": "string",
      "required": true,
      "description": "Unique outbound order ID"
    },
    "productCount": {
      "type": "integer",
      "required": true,
      "description": "Number of distinct products consumed"
    },
    "totalQuantity": {
      "type": "number",
      "required": true,
      "description": "Total quantity consumed"
    },
    "priority": {
      "type": "string",
      "enum": [
        "routine",
        "urgent"
      ],
      "required": false,
      "description": "Routine or emergency order"
    },
    "locationId": {
      "type": "string",
      "enum": [
        "COL-01",
        "COL-02",
        "COL-03",
        "COL-04",
        "COL-05",
        "COL-06",
        "COL-07",
        "COL-08",
        "COL-09",
        "COL-10",
        "FLA-01",
        "FLA-02",
        "FLA-03",
        "FLA-04"
      ],
      "required": true,
      "description": "Brasaland location: COL-01 to COL-10 are inventory locations 1 to 10; FLA-01 to FLA-04 are 11 to 14"
    },
    "country": {
      "type": "string",
      "enum": [
        "CO",
        "US"
      ],
      "required": true,
      "description": "Country of the location: COL-* is CO, FLA-* is US"
    },
    "currency": {
      "type": "string",
      "enum": [
        "COP",
        "USD"
      ],
      "required": true,
      "description": "Local currency, never converted: COP in CO, USD in US"
    },
    "productCategory": {
      "type": "string",
      "enum": [
        "protein",
        "vegetable",
        "sauce",
        "beverage",
        "packaging",
        "cleaning"
      ],
      "required": true,
      "description": "Product category of the telemetry briefing"
    },
    "productId": {
      "type": "string",
      "required": true,
      "description": "Ingredient SKU"
    },
    "quantity": {
      "type": "number",
      "required": true,
      "description": "Quantity in the unit of the ingredient"
    },
    "unit": {
      "type": "string",
      "enum": [
        "kg",
        "litre",
        "unit"
      ],
      "required": true,
      "description": "Unit of measure of the ingredient"
    }
  },
  "property_allowlist": [
    "orderId",
    "productCount",
    "totalQuantity",
    "priority",
    "locationId",
    "country",
    "currency",
    "productCategory",
    "productId",
    "quantity",
    "unit"
  ],
  "decision_enabled": "Felipe adjusts the automatic supplier order suggestion",
  "classification": "mandatory",
  "label": "MANDATORY"
}
```

---

## Part 3: Delivery Strategy (Stream vs. Batch)

### 3.1 Stream Events (Real-time Processing)

**When to use:** Decision must be made within seconds; operational alert needed.

**Events (7, plus the immediate alert of `service_error_occurred`):**

| Event | Latency Requirement | Reason |
|-------|-------------------|--------|
| `direct_stock_edit_rejected` | <100ms | Security/audit trail must capture immediately |
| `stock_threshold_triggered` | <1s | Procurement team must be alerted to order emergency stock |
| `outbound_order_allocated` | <1s | Inventory visibility must be real-time |
| `outbound_order_fulfilled` | <1s | Fulfillment tracking and delivery forecasting |
| `user_login_failed` | <1s | Threshold-based alert for credential attacks (>3 fails/10min) |
| `database_query_slow` | <1s | Performance team must identify bottlenecks |
| `background_job_failed` | <1s | Operational alert for failed automated processes |

**Infrastructure:** Stream events are written to a message queue (Kafka, Redis Streams, or Supabase Realtime) with subscribers consuming in real-time.

### 3.2 Batch Events (Periodic Aggregation)

**When to use:** Trend analysis is sufficient; decision can wait until next batch window.

**Events (27):**

| Event | Batch Window | Reason |
|-------|--------------|--------|
| `inbound_order_created` | Hourly | Procurement reviews daily; aggregates by supplier are sufficient |
| `inbound_order_received` | Daily | Reconciliation happens daily |
| `outbound_order_created` | Hourly | Operations team needs hourly aggregates; Mariana answers "how many per day" |
| `outbound_order_cancelled` | Daily | Root-cause analysis happens daily |
| `stock_validation_failed` | Daily | Error patterns emerge daily |
| `product_stock_query` | Hourly | Identify decision-critical products by daily trend |
| `user_login_successful` | Daily | Monitor location activity daily |
| `session_created` | Hourly | Capacity planning by hourly trends |
| `session_expired` | Daily | Security review of timeout patterns daily |
| `permission_denied` | Daily | Access control audit by daily aggregates |
| `api_request_completed` | Hourly (percentiles) | Performance dashboards updated hourly |
| `service_error_occurred` | Hourly alerts + daily digest | Real-time alert for critical errors; daily digest for root-cause analysis |
| `page_viewed` | Hourly | Usage patterns by location/time, updated hourly |
| `feature_clicked` | Daily | Feature adoption by daily trends |
| `workflow_abandoned` | Daily | UX friction analysis by daily metrics |
| `report_generated` | Daily | Report usage by daily metrics |
| `stock_waste_registered` | Weekly | Waste is audited with weekly figures |
| `ingredient_price_variance_detected` | Weekly | Prices are renegotiated weekly, not on each delivery |
| `api_error_response` | Hourly | Hourly rates show a failing endpoint |
| `bulk_import_started` | Hourly | Imports are reviewed after they finish |
| `bulk_import_completed` | Hourly | Imports are reviewed after they finish |
| `inventory_reconciliation_started` | Daily | Counts are planned by day |
| `inventory_reconciliation_completed` | Daily | Differences are audited by day |
| `supplier_performance_updated` | Weekly | Suppliers are compared by week |
| `cache_invalidated` | Hourly | The time each response is kept is tuned with hourly rates |
| `external_api_call` | Hourly | Hourly percentiles are enough to compare providers |
| `feature_flag_evaluated` | Hourly | Adoption is read as a trend |

---

## Part 4: High-Frequency Throttling & Debouncing

### 4.1 Throttle Rules

**Events with high frequency:**

- **`page_viewed`:** Throttle to 1 event per page per 30 seconds (avoid spam from refresh cycles)
- **`api_request_completed`:** Sample 1 in 10 requests (every 10th request to reduce volume while maintaining accuracy)
- **`feature_clicked`:** Debounce button clicks — only emit after 500ms of inactivity (prevent double-click noise)

### 4.2 Sampling Strategy for High-Volume Events

For `api_request_completed`, instead of capturing every request:
- **Deterministic sampling:** Use `hash(requestId) % 10 == 0` to consistently sample same endpoints
- **Stratified by endpoint:** Different endpoints may have different sample rates based on importance
- **P50, P95, P99:** Aggregation pipeline computes percentiles from samples; these remain accurate

---

## Part 5: Sensitive Data & Privacy Handling

### 5.1 Fields Containing PII or Sensitive Data

| Event | Sensitive Field | Type | Handling |
|-------|-----------------|------|----------|
| `direct_stock_edit_rejected` | userId, timestamp | Audit log | Retained in secure audit log; anonymised in analytics |
| `user_login_failed` | email/username attempted | Credentials | Never logged in full; only hash of username + count of fails |
| `permission_denied` | userId, resource_id | Access pattern | Anonymised by default; retained for security audit only |

### 5.2 Anonymisation Strategies

**Strategy 1: Hashing**
- Apply SHA-256 hash to email/username in failed login events
- Purpose: Link multiple failed attempts to same user without exposing credentials

**Strategy 2: Aggregation**
- Never emit individual failed login events; instead emit `login_failures_per_user_per_period`
- Aggregate: "user_id_hash had 5 failed attempts in last 10 minutes"

**Strategy 3: Exclusion**
- Never capture passwords, API keys, or credit card data in any event
- If needed for audit, store separately in encrypted audit log with separate access controls

**Strategy 4: Redaction**
- For events containing email, retain only domain: `user@acme.com` → `user@***`
- For phone numbers: `+1-555-0100` → `+1-***-****`

### 5.3 Data Retention Policy

- **Stream events (audit logs):** 90 days (then archive)
- **Batch aggregates:** 1 year
- **Sensitive data (failed logins, auth attempts):** 30 days (then delete)
- **PII:** Never persisted; only hashes retained

---

## Part 6: Risks, Exclusions & Critical Thinking

### 6.1 Events Considered & Rejected

| Event | Reason Rejected |
|-------|-----------------|
| `every_keystroke_logged` | Privacy violation; no business decision requires character-level capture |
| `customer_browsing_history` | Out of scope (not in backoffice); would require separate telemetry infrastructure |
| `meal_preparation_time_per_dish` | Requires POS integration not yet designed; defer to POS integration project |
| `supplier_payment_details` | Sensitive financial data; never captured in operational telemetry |
| `employee_location_tracking` | Privacy violation; not needed for inventory or operations decisions |
| `detailed_stack_traces` | Too noisy; only emit error type + line number for meaningful aggregation |

### 6.2 Data That Will Not Be Captured (And Why)

| Data | Reason |
|------|--------|
| Full SQL queries | Query volume too high; only emit query duration + endpoint |
| Raw request/response bodies | Payload size too large; only emit summary metrics (size, duration) |
| Employee personal data (name, DOB, address) | PII that is not needed for operational decisions |
| Customer profiles | Out of scope; belongs to CRM telemetry, not inventory system |
| Supplier pricing negotiations | Commercially sensitive; excluded from general audit logs |

### 6.3 Cost-Benefit Analysis

**High-volume events:**
- `api_request_completed`: 1,000s per hour → Sampled (1 in 10) to control storage cost
- `page_viewed`: 100s per hour → Throttled (1 per 30s per page) to reduce noise

**Benefit:** Understand performance and usage patterns with 90% accuracy at 10% storage cost

---

## Part 7: Correlating Frontend → Backend → Logs

**Example:** A user clicks "Create Order" button at 10:05:00 AM

```
1. Frontend captures click event: "feature_clicked"
   - eventId: evt-abc-123
   - requestId: req-xyz-789  ← Correlation ID
   - feature: "create_order_button"
   - timestamp: 2026-11-16T10:05:00Z

2. Frontend makes API request with header: X-Request-ID: req-xyz-789

3. Backend receives request, logs incoming: "api_request_started"
   - requestId: req-xyz-789  ← Same correlation ID
   - endpoint: POST /orders
   - userId: user-456

4. Backend processes, emits: "outbound_order_created"
   - requestId: req-xyz-789  ← Same correlation ID
   - orderId: order-999
   - timestamp: 2026-11-16T10:05:01Z

5. Developer searches logs with req-xyz-789 and can trace:
   - User click → API request → Business event → Database write → Success response
```

**Implementation:** All backend endpoints must accept `X-Request-ID` header; all events must include this in `requestId` field.

---

## Part 8: Implementation Checklist

### Phase 1: Infrastructure (Week 1-2)
- [ ] Set up message queue for stream events (Kafka, Redis Streams, or Supabase Realtime)
- [ ] Design batch aggregation pipeline (nightly jobs)
- [ ] Create event logging SDK (standardize envelope capture)
- [ ] Set up data storage (time-series DB for metrics, secure audit log for sensitive data)

### Phase 2: Core Instrumentation (Week 2-4)
- [ ] Instrument inventory operations (inbound/outbound order events)
- [ ] Add authentication logging
- [ ] Instrument API response time tracking
- [ ] Add error/exception capturing

### Phase 3: Dashboard & Alerting (Week 4-6)
- [ ] Build real-time operational dashboard (Mariana's executive view)
- [ ] Set up alerts (stock threshold, login failures, slow queries)
- [ ] Create daily/weekly report generation

### Phase 4: Validation & Optimization (Week 6+)
- [ ] Validate event data quality
- [ ] Optimize high-frequency sampling
- [ ] Archive old events per retention policy
- [ ] Gather feedback from operations team

---

## Part 9: Glossary & Definitions

- **Stream:** Real-time processing; decision needed within seconds
- **Batch:** Periodic aggregation; decision needed within hours
- **Event Envelope:** Standard JSON structure every event must follow
- **Property Allowlist:** Explicit whitelist of keys allowed in an event's properties object
- **Throttle:** Reduce frequency of emission (e.g., 1 per 30 seconds)
- **Debounce:** Delay emission until action completes (e.g., 500ms after last keystroke)
- **Sampling:** Emit only N% of events to reduce volume
- **Correlation ID:** Unique identifier (requestId) linking frontend action → backend events → logs
- **PII:** Personally Identifiable Information (email, phone, name, ID number)
- **Anonymisation:** Removing or hashing PII while retaining analytical value
- **Hot path:** Frequently executed code that emits high-volume events

---

## References

- **Company Context:** `CONTEXT.md` (Brasaland organization, 14 locations, 2 countries, Nicolás Park CTO)
- **Inventory System Constraints:** Stock modifications only via orders; direct edits rejected (audit trail requirement)
- **Event Schema Standard:** JSON Schema draft-07 (see `event-schemas.json`)
- **Telemetry Best Practices:** Hypothesis-driven capture; every event justifies its cost

---

**Next Steps:**
1. Review this plan with Nicolás Park (CTO) and Felipe Guerrero (Operations Director)
2. Validate event schemas match system architecture (see `event-schemas.json`)
3. Approve infrastructure design (stream vs. batch processing)
4. Begin Phase 1 implementation (message queue setup)


## Authentication and User Endpoint Response Contracts

Success response bodies from `services/api/auth.py`; response models exclude `hashed_password`. Error responses use FastAPI `detail`.

| Endpoint | Success response |
|---|---|
| `POST /users` (201) | UserRead: `id`, `email`, `is_active`, `role`, `created_at` |
| `POST /auth/login` | `access_token`, `token_type` (`bearer`) |
| `POST /auth/forgot-password` | `{message: string}`; generic whether email exists |
| `POST /auth/reset-password` | `{message: string}` |
| `POST /auth/change-password` | `{message: string}` |
| `GET /users` | Array of UserRead objects |
| `GET /users/{user_id}` / `PUT /users/{user_id}` | UserRead object |
| `DELETE /users/{user_id}` | Empty response (204) |
| `GET /profiles/me` / `PUT /profiles/me` | Profile: `id`, `user_id`, `name`, `phone`, `address` |
| `GET /auth/me` | UserRead fields plus nested `profile` (`id`, `user_id`, `name`, `phone`, `address`); no location |

All event catalogue entries are labeled **Mandatory** or **Self identified**, matching `event-schemas.json`.
