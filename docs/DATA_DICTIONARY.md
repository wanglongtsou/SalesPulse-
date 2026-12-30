# Data Dictionary (`DATA_DICTIONARY.md`)

## Synthetic Life Sciences Dataset (USD)

### `customers`
| Column | Type | Description |
| --- | --- | --- |
| `customer_code` | String(64) | Unique fictional account identifier (`CUST-0001`..`CUST-1000`) |
| `company_name` | String(200) | Fictional organization name |
| `industry_id` | FK | One of 8 industry classifications |
| `region_id` | FK | Geographic region (`NE`, `MA`, `SE`, `MW`, `SW`, `W`) |
| `org_size` | String(32) | `Small`, `Mid-Market`, or `Enterprise` |
| `account_created_date` | Date | Account onboarding date |
| `status` | String(32) | Observable status only (latent inactivity is never leaked here) |

### `products`
| Column | Type | Description |
| --- | --- | --- |
| `sku` | String(64) | Generic synthetic SKU (`SP-XXX-0001`) |
| `name` | String(240) | Generic fictional product name |
| `category_id` | FK | One of 13 life sciences categories |
| `list_price` | Numeric(12,4) | Base unit list price (USD) |
| `unit_cost` | Numeric(12,4) | Unit COGS (USD) |
| `gross_margin_pct` | Numeric(6,4) | `(list_price - unit_cost) / list_price` |
| `is_consumable` | Boolean | Consumable classification |
| `is_available` | Boolean | Active catalog availability |

### `sales_orders` & `order_line_items`
| Column | Type | Description |
| --- | --- | --- |
| `order_code` | String(64) | Order identifier (`ORD-000001`) |
| `order_date` | Date | Calendar order date (`2023-12-01`..`2026-11-30`) |
| `status` | String(32) | `completed` or `cancelled` |
| `is_cancellation` | Boolean | True if order was cancelled (excluded from purchase events) |
| `quantity` | Integer | Positive for purchases, negative for return lines |
| `discount_pct` | Numeric(6,4) | Line discount fraction `[0, 0.22]` |
| `gross_sales` | Numeric(14,2) | `quantity * unit_price` |
| `net_sales` | Numeric(14,2) | `gross_sales * (1 - discount_pct)` |
| `is_return` | Boolean | True if linked return adjustment line |

## Standardized Business Metrics
- **Completed Orders:** `sales_orders` where `is_cancellation = false`.
- **Gross Sales:** Sum of `gross_sales` across completed orders.
- **Net Sales:** Sum of `net_sales` across completed orders (includes negative return lines).
- **Purchase Event (for reorder/interval modeling):** Unique `(customer_id, product_id, order_date)` tuple on completed orders with positive net purchased quantity.
