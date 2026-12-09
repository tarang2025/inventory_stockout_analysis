-- =============================================================================
-- File: 03_inventory_queries.sql
-- Project: Inventory and Stock-Out Analysis System
-- Description: Operational & analytical SQL queries for Inventory, Stock-Outs,
--              Product Sales Velocity, and Supplier Lead-Time Performance.
-- =============================================================================

-- -----------------------------------------------------------------------------
-- 1. Executive Inventory Summary Query
-- -----------------------------------------------------------------------------
SELECT
    COUNT(DISTINCT p.PRODUCT_ID)                                              AS TOTAL_PRODUCTS,
    ROUND(SUM(i.CURRENT_STOCK * p.UNIT_PRICE), 2)                             AS TOTAL_INVENTORY_VALUE,
    SUM(CASE WHEN i.CURRENT_STOCK <= 0 THEN 1 ELSE 0 END)                     AS OUT_OF_STOCK_COUNT,
    SUM(CASE WHEN i.CURRENT_STOCK > 0 AND i.CURRENT_STOCK <= i.REORDER_POINT
             THEN 1 ELSE 0 END)                                               AS LOW_STOCK_COUNT,
    SUM(CASE WHEN i.CURRENT_STOCK > i.REORDER_POINT THEN 1 ELSE 0 END)        AS HEALTHY_STOCK_COUNT
FROM INVENTORY i
JOIN PRODUCTS p ON i.PRODUCT_ID = p.PRODUCT_ID;

-- -----------------------------------------------------------------------------
-- 2. Low-Stock & Out-of-Stock Detection Query (with Stock Cover Days)
-- -----------------------------------------------------------------------------
WITH DEMAND_STATS AS (
    SELECT
        PRODUCT_ID,
        ROUND(AVG(DAILY_SALES_QTY), 2) AS AVG_DAILY_DEMAND,
        ROUND(MAX(DAILY_SALES_QTY), 2) AS MAX_DAILY_DEMAND
    FROM SALES
    GROUP BY PRODUCT_ID
)
SELECT
    i.PRODUCT_ID,
    p.PRODUCT_NAME,
    p.CATEGORY,
    i.WAREHOUSE_LOCATION,
    i.CURRENT_STOCK,
    i.SAFETY_STOCK,
    i.REORDER_POINT,
    NVL(d.AVG_DAILY_DEMAND, 0)                                                AS AVG_DAILY_DEMAND,
    CASE
        WHEN NVL(d.AVG_DAILY_DEMAND, 0) > 0
        THEN ROUND(i.CURRENT_STOCK / d.AVG_DAILY_DEMAND, 2)
        ELSE NULL
    END                                                                       AS STOCK_COVER_DAYS,
    CASE
        WHEN i.CURRENT_STOCK <= 0 THEN 'Out of Stock (Red)'
        WHEN i.CURRENT_STOCK <= i.REORDER_POINT THEN 'Low Stock (Orange)'
        ELSE 'Healthy Stock (Green)'
    END                                                                       AS STOCK_STATUS,
    GREATEST(p.STANDARD_ORDER_QTY, CEIL(i.REORDER_POINT - i.CURRENT_STOCK))   AS RECOMMENDED_ORDER_QTY
FROM INVENTORY i
JOIN PRODUCTS p ON i.PRODUCT_ID = p.PRODUCT_ID
LEFT JOIN DEMAND_STATS d ON i.PRODUCT_ID = d.PRODUCT_ID
WHERE i.CURRENT_STOCK <= i.REORDER_POINT
ORDER BY i.CURRENT_STOCK ASC, NVL(d.AVG_DAILY_DEMAND, 0) DESC;

-- -----------------------------------------------------------------------------
-- 3. Product-Wise Sales Analysis & Demand Velocity Classification
-- -----------------------------------------------------------------------------
SELECT
    p.PRODUCT_ID,
    p.PRODUCT_NAME,
    p.CATEGORY,
    COUNT(s.SALE_ID)                                                          AS OBSERVATION_DAYS,
    ROUND(SUM(s.DAILY_SALES_QTY), 2)                                          AS TOTAL_UNITS_SOLD,
    ROUND(AVG(s.DAILY_SALES_QTY), 2)                                          AS AVG_DAILY_DEMAND,
    ROUND(MAX(s.DAILY_SALES_QTY), 2)                                          AS MAX_DAILY_DEMAND,
    ROUND(SUM(s.DAILY_SALES_QTY * s.UNIT_PRICE_AT_SALE), 2)                   AS TOTAL_REVENUE,
    CASE
        WHEN AVG(s.DAILY_SALES_QTY) = 0 THEN 'Zero-Demand (Dead Stock)'
        WHEN AVG(s.DAILY_SALES_QTY) >= 25 THEN 'Fast-Moving'
        WHEN AVG(s.DAILY_SALES_QTY) <= 5  THEN 'Slow-Moving'
        ELSE 'Medium-Moving'
    END                                                                       AS VELOCITY_TIER
FROM PRODUCTS p
LEFT JOIN SALES s ON p.PRODUCT_ID = s.PRODUCT_ID
GROUP BY p.PRODUCT_ID, p.PRODUCT_NAME, p.CATEGORY
ORDER BY AVG_DAILY_DEMAND DESC NULLS LAST;

-- -----------------------------------------------------------------------------
-- 4. Supplier Lead-Time & Reliability Analysis
-- -----------------------------------------------------------------------------
SELECT
    sup.SUPPLIER_ID,
    sup.SUPPLIER_NAME,
    sup.REGION,
    sup.DEFAULT_LEAD_DAYS,
    COUNT(po.PO_ID)                                                           AS TOTAL_PURCHASE_ORDERS,
    ROUND(AVG(po.ACTUAL_LEAD_DAYS), 2)                                        AS AVG_ACTUAL_LEAD_DAYS,
    MIN(po.ACTUAL_LEAD_DAYS)                                                  AS MIN_ACTUAL_LEAD_DAYS,
    MAX(po.ACTUAL_LEAD_DAYS)                                                  AS MAX_ACTUAL_LEAD_DAYS,
    ROUND(MAX(po.ACTUAL_LEAD_DAYS) - AVG(po.ACTUAL_LEAD_DAYS), 2)             AS LEAD_TIME_VARIABILITY,
    SUM(CASE WHEN po.ACTUAL_LEAD_DAYS > sup.DEFAULT_LEAD_DAYS THEN 1 ELSE 0 END) AS DELAYED_SHIPMENTS,
    ROUND(
        100.0 * SUM(CASE WHEN po.ACTUAL_LEAD_DAYS <= sup.DEFAULT_LEAD_DAYS THEN 1 ELSE 0 END)
        / NULLIF(COUNT(po.ACTUAL_LEAD_DAYS), 0),
        2
    )                                                                         AS ON_TIME_DELIVERY_PCT
FROM SUPPLIERS sup
LEFT JOIN PURCHASE_ORDERS po ON sup.SUPPLIER_ID = po.SUPPLIER_ID
GROUP BY sup.SUPPLIER_ID, sup.SUPPLIER_NAME, sup.REGION, sup.DEFAULT_LEAD_DAYS
ORDER BY AVG_ACTUAL_LEAD_DAYS DESC NULLS LAST;

-- -----------------------------------------------------------------------------
-- 5. Category-Level Inventory Value & Exposure
-- -----------------------------------------------------------------------------
SELECT
    p.CATEGORY,
    COUNT(DISTINCT p.PRODUCT_ID)                                              AS SKU_COUNT,
    ROUND(SUM(i.CURRENT_STOCK), 2)                                            AS TOTAL_UNITS_ON_HAND,
    ROUND(SUM(i.CURRENT_STOCK * p.UNIT_PRICE), 2)                             AS INVENTORY_VALUE,
    SUM(CASE WHEN i.CURRENT_STOCK <= i.REORDER_POINT THEN 1 ELSE 0 END)       AS AT_RISK_SKUS
FROM PRODUCTS p
JOIN INVENTORY i ON p.PRODUCT_ID = i.PRODUCT_ID
GROUP BY p.CATEGORY
ORDER BY INVENTORY_VALUE DESC;
