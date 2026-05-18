# KPI Definitions — Olist E-commerce Platform

This document defines the key business metrics used in the Lens analytics platform. All monetary values are in Brazilian Reais (BRL, R$).

---

## GMV — Gross Merchandise Value

**Definition:** Total value of all goods sold through the marketplace before deductions (returns, cancellations, fees).

**In Olist context:** Sum of `payment_value` from `order_payments`, optionally filtered by `order_status = 'delivered'` for a cleaner "realized GMV".

**SQL:**
```sql
-- Total GMV (all orders)
SELECT SUM(payment_value) FROM order_payments;

-- Realized GMV (delivered orders only)
SELECT SUM(op.payment_value)
FROM order_payments op
JOIN orders o ON op.order_id = o.order_id
WHERE o.order_status = 'delivered';
```

**Baseline:** R$16.01M total across the dataset (Sep 2016 – Oct 2018).

**Dimensions to slice by:** category, seller state, customer state, month, payment type.

---

## Average Order Value (AOV)

**Definition:** Average revenue per order.

**SQL:**
```sql
SELECT AVG(payment_value) FROM order_payments;
```

**Baseline:** R$154.10 per order.

**Note:** An order can have multiple payment rows (split payments). Sum per order_id first, then average.

```sql
SELECT AVG(order_total)
FROM (SELECT order_id, SUM(payment_value) AS order_total FROM order_payments GROUP BY order_id) t;
```

---

## Review Score / Customer Satisfaction

**Definition:** Average star rating (1–5) given by customers after delivery.

**SQL:**
```sql
SELECT AVG(review_score) FROM order_reviews;
```

**Baseline:** 4.09 average (skewed positive — 57% of reviews are 5★, but 11.5% are 1★).

**Interpretation:**
- Score ≥ 4.0: healthy satisfaction
- Score < 3.5: flag for investigation
- 1★ reviews often signal delivery failures or product misrepresentation

**Dimensions to slice by:** product category, seller, seller state, delivery time bucket.

---

## Delivery Time

**Definition:** Number of days from order placement to customer receipt.

**SQL:**
```sql
SELECT AVG(EXTRACT(EPOCH FROM (order_delivered_customer_date - order_purchase_timestamp)) / 86400)
FROM orders
WHERE order_delivered_customer_date IS NOT NULL;
```

**Baseline:** 12.6 days average across all delivered orders.

**Related metrics:**
- **Carrier handoff time:** `order_delivered_carrier_date - order_purchase_timestamp` (seller responsibility)
- **Last-mile time:** `order_delivered_customer_date - order_delivered_carrier_date` (logistics responsibility)
- **On-time rate:** % of orders where `order_delivered_customer_date <= order_estimated_delivery_date`

**Baseline on-time rate:** 91.9%.

---

## On-Time Delivery Rate

**Definition:** Percentage of delivered orders that arrived on or before the estimated delivery date.

**SQL:**
```sql
SELECT
  ROUND(100.0 * SUM(CASE WHEN order_delivered_customer_date <= order_estimated_delivery_date THEN 1 ELSE 0 END)
        / COUNT(*), 1) AS on_time_pct
FROM orders
WHERE order_delivered_customer_date IS NOT NULL
  AND order_estimated_delivery_date IS NOT NULL;
```

**Baseline:** 91.9%.

---

## Cancellation Rate

**Definition:** Percentage of orders that were canceled.

**SQL:**
```sql
SELECT ROUND(100.0 * SUM(CASE WHEN order_status = 'canceled' THEN 1 ELSE 0 END) / COUNT(*), 2)
FROM orders;
```

**Note:** Also check `unavailable` status — these are orders where the product became unavailable after purchase.

---

## Repeat Purchase Rate

**Definition:** Percentage of unique customers who placed more than one order.

**In Olist context:** Use `customer_unique_id` (not `customer_id`) since each order creates a new `customer_id`.

**SQL:**
```sql
SELECT
  ROUND(100.0 * SUM(CASE WHEN order_count > 1 THEN 1 ELSE 0 END) / COUNT(*), 2) AS repeat_rate_pct
FROM (
  SELECT customer_unique_id, COUNT(DISTINCT o.order_id) AS order_count
  FROM customers c
  JOIN orders o ON c.customer_id = o.customer_id
  GROUP BY customer_unique_id
) t;
```

**Note:** Olist's repeat purchase rate is known to be low (~3%) — most customers are one-time buyers, which is a known platform characteristic.

---

## Seller Performance Score

**Composite metric** combining:
1. Average review score for their orders
2. On-time shipping rate (seller handoff before `shipping_limit_date`)
3. Order volume

**SQL (review score component):**
```sql
SELECT oi.seller_id, AVG(r.review_score) AS avg_score, COUNT(*) AS review_count
FROM order_items oi
JOIN orders o ON oi.order_id = o.order_id
JOIN order_reviews r ON o.order_id = r.order_id
GROUP BY oi.seller_id
HAVING COUNT(*) >= 10;  -- minimum volume for reliability
```

---

## Freight Cost Ratio

**Definition:** Freight cost as a percentage of item price. High ratios indicate poor unit economics for low-value items shipped long distances.

**SQL:**
```sql
SELECT ROUND(100.0 * AVG(freight_value / NULLIF(price, 0)), 2) AS freight_ratio_pct
FROM order_items;
```

---

## Revenue by Category

**Definition:** Total GMV attributed to each product category.

**SQL:**
```sql
SELECT t.product_category_name_english, SUM(oi.price) AS category_gmv
FROM order_items oi
JOIN products p ON oi.product_id = p.product_id
JOIN product_category_name_translation t ON p.product_category_name = t.product_category_name
GROUP BY 1
ORDER BY 2 DESC;
```
