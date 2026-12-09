-- =============================================================================
-- File: 04_create_views.sql
-- Project: Inventory and Stock-Out Analysis System
-- Description: Reporting SQL Views powering Streamlit & Power BI dashboards
-- =============================================================================

-- -----------------------------------------------------------------------------
-- 1. Product Reorder Point & Operational Status View
-- -----------------------------------------------------------------------------
CREATE OR REPLACE VIEW VW_PRODUCT_ROP_STATUS AS
WITH DEMAND_AGG AS (
    SELECT
        PRODUCT_ID,
        AVG(DAILY_SALES_QTY) AS AVG_DAILY_DEMAND,
        MAX(DAILY_SALES_QTY) AS MAX_DAILY_DEMAND,
        SUM(DAILY_SALES_QTY) AS TOTAL_UNITS_SOLD
    FROM SALES
    GROUP BY PRODUCT_ID
),
LEAD_AGG AS (
    SELECT
        p.PRODUCT_ID,
        NVL(AVG(po.ACTUAL_LEAD_DAYS), s.DEFAULT_LEAD_DAYS) AS AVG_LEAD_TIME,
        NVL(MAX(po.ACTUAL_LEAD_DAYS), s.DEFAULT_LEAD_DAYS) AS MAX_LEAD_TIME
    FROM PRODUCTS p
    JOIN SUPPLIERS s ON p.SUPPLIER_ID = s.SUPPLIER_ID
    LEFT JOIN PURCHASE_ORDERS po
        ON p.PRODUCT_ID = po.PRODUCT_ID
       AND po.ACTUAL_LEAD_DAYS IS NOT NULL
    GROUP BY p.PRODUCT_ID, s.DEFAULT_LEAD_DAYS
)
SELECT
    p.PRODUCT_ID,
    p.PRODUCT_NAME,
    p.CATEGORY,
    p.SUPPLIER_ID,
    sup.SUPPLIER_NAME,
    i.WAREHOUSE_LOCATION,
    i.CURRENT_STOCK,
    p.UNIT_PRICE,
    ROUND(i.CURRENT_STOCK * p.UNIT_PRICE, 2) AS INVENTORY_VALUE,
    ROUND(NVL(d.AVG_DAILY_DEMAND, 0), 2)     AS AVG_DAILY_DEMAND,
    ROUND(NVL(d.MAX_DAILY_DEMAND, 0), 2)     AS MAX_DAILY_DEMAND,
    ROUND(l.AVG_LEAD_TIME, 2)                AS AVG_LEAD_TIME,
    ROUND(l.MAX_LEAD_TIME, 2)                AS MAX_LEAD_TIME,
    ROUND(
        GREATEST(
            0,
            (NVL(d.MAX_DAILY_DEMAND, 0) * l.MAX_LEAD_TIME)
            - (NVL(d.AVG_DAILY_DEMAND, 0) * l.AVG_LEAD_TIME)
        ),
        2
    ) AS CALC_SAFETY_STOCK,
    ROUND(
        (NVL(d.AVG_DAILY_DEMAND, 0) * l.AVG_LEAD_TIME)
        + GREATEST(
            0,
            (NVL(d.MAX_DAILY_DEMAND, 0) * l.MAX_LEAD_TIME)
            - (NVL(d.AVG_DAILY_DEMAND, 0) * l.AVG_LEAD_TIME)
        ),
        2
    ) AS CALC_REORDER_POINT,
    CASE
        WHEN NVL(d.AVG_DAILY_DEMAND, 0) > 0
        THEN ROUND(i.CURRENT_STOCK / d.AVG_DAILY_DEMAND, 2)
        ELSE NULL
    END AS STOCK_COVER_DAYS,
    CASE
        WHEN i.CURRENT_STOCK <= 0 THEN 'Out of Stock'
        WHEN i.CURRENT_STOCK <= (
            (NVL(d.AVG_DAILY_DEMAND, 0) * l.AVG_LEAD_TIME)
            + GREATEST(0, (NVL(d.MAX_DAILY_DEMAND, 0) * l.MAX_LEAD_TIME)
                          - (NVL(d.AVG_DAILY_DEMAND, 0) * l.AVG_LEAD_TIME))
        ) THEN 'Low Stock'
        ELSE 'Healthy Stock'
    END AS STOCK_STATUS
FROM PRODUCTS p
JOIN SUPPLIERS sup ON p.SUPPLIER_ID = sup.SUPPLIER_ID
JOIN INVENTORY i   ON p.PRODUCT_ID = i.PRODUCT_ID
LEFT JOIN DEMAND_AGG d ON p.PRODUCT_ID = d.PRODUCT_ID
LEFT JOIN LEAD_AGG l   ON p.PRODUCT_ID = l.PRODUCT_ID;

-- -----------------------------------------------------------------------------
-- 2. Executive KPI Summary View
-- -----------------------------------------------------------------------------
CREATE OR REPLACE VIEW VW_EXECUTIVE_INVENTORY_KPI AS
SELECT
    COUNT(DISTINCT PRODUCT_ID)                                             AS TOTAL_PRODUCTS,
    ROUND(SUM(INVENTORY_VALUE), 2)                                         AS TOTAL_INVENTORY_VALUE,
    SUM(CASE WHEN STOCK_STATUS = 'Out of Stock' THEN 1 ELSE 0 END)         AS OUT_OF_STOCK_PRODUCTS,
    SUM(CASE WHEN STOCK_STATUS = 'Low Stock' THEN 1 ELSE 0 END)            AS LOW_STOCK_PRODUCTS,
    SUM(CASE WHEN STOCK_STATUS = 'Healthy Stock' THEN 1 ELSE 0 END)        AS HEALTHY_STOCK_PRODUCTS,
    ROUND(AVG(STOCK_COVER_DAYS), 2)                                        AS AVG_STOCK_COVER_DAYS
FROM VW_PRODUCT_ROP_STATUS;

-- -----------------------------------------------------------------------------
-- 3. Active Stock Alerts View
-- -----------------------------------------------------------------------------
CREATE OR REPLACE VIEW VW_LOW_STOCK_ALERTS_SUMMARY AS
SELECT
    a.ALERT_ID,
    a.PRODUCT_ID,
    p.PRODUCT_NAME,
    p.CATEGORY,
    sup.SUPPLIER_NAME,
    a.WAREHOUSE_LOCATION,
    a.CURRENT_STOCK,
    a.REORDER_POINT,
    a.SHORTFALL_QTY,
    a.ALERT_TYPE,
    a.ALERT_SEVERITY,
    a.ALERT_STATUS,
    a.ALERT_MESSAGE,
    a.CREATED_AT
FROM STOCK_ALERTS a
JOIN PRODUCTS p    ON a.PRODUCT_ID = p.PRODUCT_ID
JOIN SUPPLIERS sup ON p.SUPPLIER_ID = sup.SUPPLIER_ID
WHERE a.ALERT_STATUS = 'ACTIVE';

-- -----------------------------------------------------------------------------
-- 4. Supplier Performance View
-- -----------------------------------------------------------------------------
CREATE OR REPLACE VIEW VW_SUPPLIER_PERFORMANCE AS
SELECT
    s.SUPPLIER_ID,
    s.SUPPLIER_NAME,
    s.REGION,
    s.DEFAULT_LEAD_DAYS,
    s.RELIABILITY_SCORE,
    COUNT(DISTINCT p.PRODUCT_ID)                                           AS SUPPLIED_SKUS,
    COUNT(po.PO_ID)                                                        AS TOTAL_POS,
    ROUND(AVG(po.ACTUAL_LEAD_DAYS), 2)                                     AS AVG_LEAD_TIME_DAYS,
    MAX(po.ACTUAL_LEAD_DAYS)                                               AS MAX_LEAD_TIME_DAYS,
    ROUND(
        100.0 * SUM(CASE WHEN po.ACTUAL_LEAD_DAYS <= s.DEFAULT_LEAD_DAYS THEN 1 ELSE 0 END)
        / NULLIF(COUNT(po.ACTUAL_LEAD_DAYS), 0),
        2
    ) AS ON_TIME_RATE_PCT
FROM SUPPLIERS s
LEFT JOIN PRODUCTS p         ON s.SUPPLIER_ID = p.SUPPLIER_ID
LEFT JOIN PURCHASE_ORDERS po ON s.SUPPLIER_ID = po.SUPPLIER_ID
GROUP BY s.SUPPLIER_ID, s.SUPPLIER_NAME, s.REGION, s.DEFAULT_LEAD_DAYS, s.RELIABILITY_SCORE;
