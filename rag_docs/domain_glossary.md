# Domain Glossary — Olist E-commerce Platform

Definitions of terms specific to Brazilian e-commerce and the Olist dataset.

---

## Olist Platform Terms

**Olist**
A Brazilian marketplace enabler (not a retailer). Olist allows small and medium sellers to list products on major Brazilian marketplaces (Mercado Livre, B2W, etc.) under a single unified storefront. Olist handles logistics coordination and seller reputation.

**Seller**
An independent merchant who sells through Olist. Sellers are responsible for packaging and handing off orders to the logistics carrier by the `shipping_limit_date`. Most sellers are concentrated in São Paulo state (SP).

**Customer**
End consumer who purchases through the Olist-powered storefront. Note: in the dataset, `customer_id` is order-scoped (a new ID per order). Use `customer_unique_id` to track a real person across multiple orders.

**customer_id vs customer_unique_id**
- `customer_id`: unique per order — do NOT use for repeat purchase analysis
- `customer_unique_id`: unique per real person — use this for cohort or retention analysis

**order_item_id**
Sequential index of an item within a single order (1, 2, 3…). An order with 3 items will have order_item_id values 1, 2, 3. Not a globally unique item identifier.

---

## Order Lifecycle

An order moves through these statuses in sequence:

```
created → approved → processing → invoiced → shipped → delivered
                                                      ↘ canceled
                                                      ↘ unavailable
```

| Status | Meaning |
|---|---|
| `created` | Order placed, awaiting payment confirmation |
| `approved` | Payment approved |
| `processing` | Seller is preparing the order |
| `invoiced` | Fiscal invoice (nota fiscal) issued |
| `shipped` | Carrier has picked up the order |
| `delivered` | Customer confirmed receipt |
| `canceled` | Order canceled at any point |
| `unavailable` | Product became unavailable after order was placed |

**Delivered orders** are the primary analysis population for most KPIs. Filter to `order_status = 'delivered'` unless explicitly analyzing cancellations or funnel drop-off.

---

## Brazilian E-commerce Terms

**Boleto Bancário (boleto)**
A Brazilian payment slip — essentially a bank-issued invoice that customers pay in cash at banks, ATMs, or online banking. Common among unbanked consumers. Boleto payments can take 1–3 business days to confirm, which can delay order approval.

**Parcelamento (installments)**
Installment payments are extremely common in Brazil. Customers splitting a purchase into 6–12 monthly installments (`payment_installments`) is standard practice, especially for higher-value items. This does NOT mean the seller waits — Olist/marketplace fronts the payment.

**Nota Fiscal**
Brazilian fiscal invoice (tax receipt) required by law for all commercial transactions. The `invoiced` order status corresponds to this being issued.

**CEP (Código de Endereçamento Postal)**
Brazilian postal code. The dataset uses the first 5 digits (`zip_code_prefix`) rather than the full 8-digit CEP. One prefix maps to multiple lat/lng points in the `geolocation` table.

**Frete (freight)**
Shipping cost. In Brazil, freight costs are often high relative to product price for remote regions (North/Northeast states). High `freight_value` relative to `price` is a unit economics concern.

**Brazilian State Codes**
The dataset uses 2-letter IBGE state codes:

| Code | State | Region |
|---|---|---|
| SP | São Paulo | Southeast |
| RJ | Rio de Janeiro | Southeast |
| MG | Minas Gerais | Southeast |
| RS | Rio Grande do Sul | South |
| PR | Paraná | South |
| SC | Santa Catarina | South |
| BA | Bahia | Northeast |
| GO | Goiás | Central-West |
| DF | Distrito Federal (Brasília) | Central-West |
| ES | Espírito Santo | Southeast |
| PE | Pernambuco | Northeast |
| CE | Ceará | Northeast |
| MA | Maranhão | Northeast |
| AM | Amazonas | North |
| PA | Pará | North |

Southeast (SP, RJ, MG, ES) dominates both customer base and seller concentration.

---

## Analytics Terms

**Cross-dimensional analysis**
Queries that combine two or more business dimensions, e.g. "review score by product category AND seller state." The Olist dataset is rich for this: geography × category × time × seller.

**Cohort**
A group of customers defined by a shared characteristic at a point in time, e.g. "customers who first purchased in January 2018." Use `order_purchase_timestamp` + `customer_unique_id` to build cohorts.

**Seller concentration**
The Olist seller base is small (3,095 sellers). A small number of high-volume sellers can disproportionately affect platform-wide KPIs. Always check whether aggregate trends are driven by a few outliers.

**Review lag**
Reviews are not submitted immediately — `review_creation_date` is typically several days after `order_delivered_customer_date`. The dataset includes the survey creation date and the customer response timestamp (`review_answer_timestamp`).

**Geolocation fan-out**
The `geolocation` table has ~1M rows for ~19k unique zip prefixes (multiple coordinate points per prefix). Always aggregate (e.g. `AVG(lat), AVG(lng)`) or use `DISTINCT ON` when joining to avoid row multiplication.
