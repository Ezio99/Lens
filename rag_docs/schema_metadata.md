# Olist Database Schema Metadata

Database: PostgreSQL. Dataset: Brazilian Olist E-commerce, Sep 2016 – Oct 2018.

---

## Table: orders
**Row count:** 99,441  
**Primary key:** order_id  
**Description:** One row per order. Central table — joins to all other tables via order_id or customer_id.

| Column | Type | Nullable | Notes |
|---|---|---|---|
| order_id | TEXT | NO | Unique order identifier |
| customer_id | TEXT | NO | FK → customers.customer_id |
| order_status | TEXT | YES | One of: delivered, shipped, canceled, invoiced, processing, created, approved, unavailable |
| order_purchase_timestamp | TIMESTAMP | YES | When the customer placed the order |
| order_approved_at | TIMESTAMP | YES | Payment approval time |
| order_delivered_carrier_date | TIMESTAMP | YES | When seller handed to logistics carrier |
| order_delivered_customer_date | TIMESTAMP | YES | Actual delivery to customer |
| order_estimated_delivery_date | TIMESTAMP | YES | Estimated delivery promised at purchase |

**Sample values:**
- order_status distribution: delivered (majority), shipped, canceled, invoiced, processing, created, approved, unavailable
- Date range: 2016-09-04 to 2018-10-17
- Average delivery time: 12.6 days from purchase to delivery
- On-time delivery rate: 91.9% (delivered before or on estimated date)

---

## Table: order_items
**Row count:** 112,650  
**Primary key:** (order_id, order_item_id)  
**Description:** One row per item within an order. An order can have multiple items from different sellers.

| Column | Type | Nullable | Notes |
|---|---|---|---|
| order_id | TEXT | NO | FK → orders.order_id |
| order_item_id | INTEGER | NO | Sequential item number within the order (1, 2, 3…) |
| product_id | TEXT | NO | FK → products.product_id |
| seller_id | TEXT | NO | FK → sellers.seller_id |
| shipping_limit_date | TIMESTAMP | YES | Deadline for seller to ship |
| price | NUMERIC | YES | Item price in BRL |
| freight_value | NUMERIC | YES | Freight cost for this item in BRL |

**Sample values:**
- price: min R$0.85, avg R$120.65, max R$6,735.00
- freight_value: min R$0.00, avg R$19.99, max R$409.68

---

## Table: customers
**Row count:** 99,441  
**Primary key:** customer_id  
**Description:** One row per order-customer pair. Note: customer_unique_id identifies the real person; one person can have multiple customer_ids if they placed multiple orders.

| Column | Type | Nullable | Notes |
|---|---|---|---|
| customer_id | TEXT | NO | Order-scoped customer ID (FK from orders) |
| customer_unique_id | TEXT | NO | Real person identifier (use for repeat purchase analysis) |
| customer_zip_code_prefix | TEXT | YES | 5-digit zip prefix → joins to geolocation |
| customer_city | TEXT | YES | Customer city name |
| customer_state | TEXT | YES | 2-letter Brazilian state code |

**Sample values:**
- Top states: SP (41,746), RJ (12,852), MG (11,635), RS (5,466), PR (5,045)
- São Paulo alone accounts for ~42% of customers

---

## Table: products
**Row count:** 32,951  
**Primary key:** product_id  
**Description:** Product catalog. Category names are in Portuguese — join to product_category_name_translation for English names.

| Column | Type | Nullable | Notes |
|---|---|---|---|
| product_id | TEXT | NO | Unique product identifier |
| product_category_name | TEXT | YES | Portuguese category name; FK → product_category_name_translation |
| product_name_lenght | INTEGER | YES | Character count of product name (note: typo in source data) |
| product_description_lenght | INTEGER | YES | Character count of product description |
| product_photos_qty | INTEGER | YES | Number of product photos |
| product_weight_g | NUMERIC | YES | Weight in grams |
| product_length_cm | NUMERIC | YES | Length in cm |
| product_height_cm | NUMERIC | YES | Height in cm |
| product_width_cm | NUMERIC | YES | Width in cm |

**Sample values (top 10 categories by product count):**
bed_bath_table (3,029), sports_leisure (2,867), furniture_decor (2,657), health_beauty (2,444), housewares (2,335), auto (1,900), computers_accessories (1,639), toys (1,411), watches_gifts (1,329), telephony (1,134)

---

## Table: sellers
**Row count:** 3,095  
**Primary key:** seller_id  
**Description:** Marketplace sellers. Highly concentrated in SP state.

| Column | Type | Nullable | Notes |
|---|---|---|---|
| seller_id | TEXT | NO | Unique seller identifier |
| seller_zip_code_prefix | TEXT | YES | 5-digit zip prefix → joins to geolocation |
| seller_city | TEXT | YES | Seller city name |
| seller_state | TEXT | YES | 2-letter Brazilian state code |

**Sample values:**
- States present: AC, AM, BA, CE, DF, ES, GO, MA, MG, MS, MT, PA, PB, PE, PI, PR, RJ, RN, RO, RS, SC, SE, SP
- Majority of sellers are in SP (São Paulo)

---

## Table: order_reviews
**Row count:** 99,224  
**Primary key:** none (review_id has duplicates in source data — known data quality issue)  
**Description:** Customer reviews submitted after delivery. Not every order has a review.

| Column | Type | Nullable | Notes |
|---|---|---|---|
| review_id | TEXT | YES | Review identifier (not unique — 814 duplicates in source data) |
| order_id | TEXT | YES | FK → orders.order_id |
| review_score | INTEGER | YES | 1–5 star rating |
| review_comment_title | TEXT | YES | Optional short title |
| review_comment_message | TEXT | YES | Optional free-text comment |
| review_creation_date | TIMESTAMP | YES | When the review was created |
| review_answer_timestamp | TIMESTAMP | YES | When Olist responded |

**Sample values:**
- Score distribution: 5★ (57,328), 4★ (19,142), 3★ (8,179), 2★ (3,151), 1★ (11,424)
- Average score: 3.0 (skewed by high 5★ volume and a significant 1★ tail)

---

## Table: order_payments
**Row count:** 103,886  
**Primary key:** (order_id, payment_sequential)  
**Description:** Payment records. One order can have multiple payment rows if split across methods or installments.

| Column | Type | Nullable | Notes |
|---|---|---|---|
| order_id | TEXT | NO | FK → orders.order_id |
| payment_sequential | INTEGER | NO | Payment number within the order (1-based) |
| payment_type | TEXT | YES | One of: credit_card, boleto, voucher, debit_card, not_defined |
| payment_installments | INTEGER | YES | Number of installments (1 = paid in full) |
| payment_value | NUMERIC | YES | Amount paid in BRL |

**Sample values:**
- Payment types: credit_card (dominant), boleto, voucher, debit_card, not_defined
- Installment split: 1 installment (52,546), 2–6 installments (39,131), 7+ installments (12,207)
- Average order value: R$154.10
- Total GMV across dataset: R$16.01M

---

## Table: geolocation
**Row count:** 1,000,163  
**Primary key:** none (multiple lat/lng per zip prefix — intentional, represents different points within a zip area)  
**Description:** Maps Brazilian zip code prefixes to lat/lng coordinates. Join via customer_zip_code_prefix or seller_zip_code_prefix.

| Column | Type | Nullable | Notes |
|---|---|---|---|
| geolocation_zip_code_prefix | TEXT | YES | 5-digit zip prefix |
| geolocation_lat | NUMERIC | YES | Latitude |
| geolocation_lng | NUMERIC | YES | Longitude |
| geolocation_city | TEXT | YES | City name |
| geolocation_state | TEXT | YES | 2-letter state code |

**Usage note:** When joining to customers or sellers, use DISTINCT or aggregate (e.g. AVG lat/lng) to avoid row multiplication.

---

## Table: product_category_name_translation
**Row count:** 71  
**Primary key:** product_category_name  
**Description:** Lookup table translating Portuguese category names to English.

| Column | Type | Nullable | Notes |
|---|---|---|---|
| product_category_name | TEXT | NO | Portuguese name (FK from products) |
| product_category_name_english | TEXT | YES | English translation |

**Usage:** Always join this table when displaying or filtering by product category in English.

---

## Key Join Patterns

```sql
-- Order value with product category
SELECT t.product_category_name_english, SUM(oi.price) as revenue
FROM order_items oi
JOIN products p ON oi.product_id = p.product_id
JOIN product_category_name_translation t ON p.product_category_name = t.product_category_name
GROUP BY 1;

-- Average review score by seller state
SELECT s.seller_state, AVG(r.review_score)
FROM order_reviews r
JOIN orders o ON r.order_id = o.order_id
JOIN order_items oi ON o.order_id = oi.order_id
JOIN sellers s ON oi.seller_id = s.seller_id
GROUP BY 1;

-- Delivery time in days
SELECT AVG(EXTRACT(EPOCH FROM (order_delivered_customer_date - order_purchase_timestamp)) / 86400)
FROM orders
WHERE order_delivered_customer_date IS NOT NULL;
```
