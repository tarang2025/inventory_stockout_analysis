-- =============================================================================
-- File: 05_stock_alert_procedure.sql
-- Project: Inventory and Stock-Out Analysis System
-- Description: PL/SQL Stored Procedure GENERATE_STOCK_ALERTS
--   - Checks current stock against dynamically calculated Reorder Point
--   - Identifies Out-of-Stock, Below-Safety-Stock, and Low-Stock products
--   - Inserts alerts into STOCK_ALERTS while avoiding duplicate ACTIVE alerts
--   - Auto-resolves ACTIVE alerts if stock has recovered above Reorder Point
--   - Includes structured exception handling and transaction safety
-- =============================================================================

CREATE OR REPLACE PROCEDURE GENERATE_STOCK_ALERTS (
    p_warehouse_filter IN VARCHAR2 DEFAULT NULL,
    p_alerts_created   OUT NUMBER,
    p_alerts_resolved  OUT NUMBER
) AS
    CURSOR c_inventory_eval IS
        SELECT
            v.PRODUCT_ID,
            v.PRODUCT_NAME,
            v.WAREHOUSE_LOCATION,
            v.CURRENT_STOCK,
            v.CALC_SAFETY_STOCK  AS SAFETY_STOCK,
            v.CALC_REORDER_POINT AS REORDER_POINT,
            v.STOCK_STATUS
        FROM VW_PRODUCT_ROP_STATUS v
        WHERE (p_warehouse_filter IS NULL OR v.WAREHOUSE_LOCATION = p_warehouse_filter);

    v_existing_active_cnt NUMBER := 0;
    v_alert_type          VARCHAR2(30);
    v_alert_severity      VARCHAR2(15);
    v_alert_message       VARCHAR2(400);
    v_shortfall           NUMBER(12, 2);

    e_invalid_warehouse   EXCEPTION;
    v_wh_check            NUMBER := 0;
BEGIN
    p_alerts_created  := 0;
    p_alerts_resolved := 0;

    -- Validate optional warehouse filter
    IF p_warehouse_filter IS NOT NULL THEN
        SELECT COUNT(*) INTO v_wh_check
        FROM INVENTORY
        WHERE WAREHOUSE_LOCATION = p_warehouse_filter;

        IF v_wh_check = 0 THEN
            RAISE e_invalid_warehouse;
        END IF;
    END IF;

    -- 1. Synchronize calculated Safety Stock and Reorder Point back to INVENTORY
    FOR rec IN c_inventory_eval LOOP
        UPDATE INVENTORY
        SET SAFETY_STOCK  = rec.SAFETY_STOCK,
            REORDER_POINT = rec.REORDER_POINT,
            UPDATED_AT    = CURRENT_TIMESTAMP
        WHERE PRODUCT_ID         = rec.PRODUCT_ID
          AND WAREHOUSE_LOCATION = rec.WAREHOUSE_LOCATION;

        -- 2. Check if SKU requires an alert
        IF rec.CURRENT_STOCK <= rec.REORDER_POINT THEN
            v_shortfall := GREATEST(0, ROUND(rec.REORDER_POINT - rec.CURRENT_STOCK, 2));

            IF rec.CURRENT_STOCK <= 0 THEN
                v_alert_type     := 'OUT_OF_STOCK';
                v_alert_severity := 'CRITICAL';
                v_alert_message  := 'CRITICAL: ' || rec.PRODUCT_NAME || ' (' || rec.PRODUCT_ID ||
                                    ') is OUT OF STOCK at ' || rec.WAREHOUSE_LOCATION ||
                                    '. Immediate replenishment required.';
            ELSIF rec.CURRENT_STOCK <= rec.SAFETY_STOCK AND rec.SAFETY_STOCK > 0 THEN
                v_alert_type     := 'BELOW_SAFETY_STOCK';
                v_alert_severity := 'HIGH';
                v_alert_message  := 'HIGH RISK: ' || rec.PRODUCT_NAME || ' (' || rec.PRODUCT_ID ||
                                    ') stock (' || rec.CURRENT_STOCK || ') breached Safety Stock (' ||
                                    rec.SAFETY_STOCK || ') at ' || rec.WAREHOUSE_LOCATION || '.';
            ELSE
                v_alert_type     := 'LOW_STOCK_REORDER';
                v_alert_severity := 'MEDIUM';
                v_alert_message  := 'REORDER NEEDED: ' || rec.PRODUCT_NAME || ' (' || rec.PRODUCT_ID ||
                                    ') stock (' || rec.CURRENT_STOCK || ') is at/below ROP (' ||
                                    rec.REORDER_POINT || ') at ' || rec.WAREHOUSE_LOCATION || '.';
            END IF;

            -- Prevent duplicate ACTIVE alerts for the same product + warehouse + alert_type
            SELECT COUNT(*)
            INTO v_existing_active_cnt
            FROM STOCK_ALERTS
            WHERE PRODUCT_ID         = rec.PRODUCT_ID
              AND WAREHOUSE_LOCATION = rec.WAREHOUSE_LOCATION
              AND ALERT_STATUS       = 'ACTIVE'
              AND ALERT_TYPE         = v_alert_type;

            IF v_existing_active_cnt = 0 THEN
                -- Resolve any superseded lower-severity active alert for same SKU/warehouse
                UPDATE STOCK_ALERTS
                SET ALERT_STATUS = 'RESOLVED',
                    RESOLVED_AT  = CURRENT_TIMESTAMP
                WHERE PRODUCT_ID         = rec.PRODUCT_ID
                  AND WAREHOUSE_LOCATION = rec.WAREHOUSE_LOCATION
                  AND ALERT_STATUS       = 'ACTIVE'
                  AND ALERT_TYPE        <> v_alert_type;

                INSERT INTO STOCK_ALERTS (
                    PRODUCT_ID,
                    WAREHOUSE_LOCATION,
                    CURRENT_STOCK,
                    REORDER_POINT,
                    SHORTFALL_QTY,
                    ALERT_TYPE,
                    ALERT_SEVERITY,
                    ALERT_STATUS,
                    ALERT_MESSAGE
                ) VALUES (
                    rec.PRODUCT_ID,
                    rec.WAREHOUSE_LOCATION,
                    rec.CURRENT_STOCK,
                    rec.REORDER_POINT,
                    v_shortfall,
                    v_alert_type,
                    v_alert_severity,
                    'ACTIVE',
                    v_alert_message
                );

                p_alerts_created := p_alerts_created + 1;
            END IF;

        ELSE
            -- 3. Stock recovered above Reorder Point: resolve any open ACTIVE alerts
            UPDATE STOCK_ALERTS
            SET ALERT_STATUS = 'RESOLVED',
                RESOLVED_AT  = CURRENT_TIMESTAMP
            WHERE PRODUCT_ID         = rec.PRODUCT_ID
              AND WAREHOUSE_LOCATION = rec.WAREHOUSE_LOCATION
              AND ALERT_STATUS       = 'ACTIVE';

            p_alerts_resolved := p_alerts_resolved + SQL%ROWCOUNT;
        END IF;
    END LOOP;

    COMMIT;
    DBMS_OUTPUT.PUT_LINE(
        'GENERATE_STOCK_ALERTS completed. Created: ' || p_alerts_created ||
        ', Auto-Resolved: ' || p_alerts_resolved
    );

EXCEPTION
    WHEN e_invalid_warehouse THEN
        ROLLBACK;
        RAISE_APPLICATION_ERROR(
            -20001,
            'Invalid warehouse filter specified: ' || NVL(p_warehouse_filter, 'NULL')
        );
    WHEN NO_DATA_FOUND THEN
        ROLLBACK;
        DBMS_OUTPUT.PUT_LINE('No inventory data found for alert evaluation.');
    WHEN DUP_VAL_ON_INDEX THEN
        ROLLBACK;
        RAISE_APPLICATION_ERROR(-20002, 'Duplicate stock alert key encountered.');
    WHEN OTHERS THEN
        ROLLBACK;
        DBMS_OUTPUT.PUT_LINE('Error in GENERATE_STOCK_ALERTS: ' || SQLCODE || ' - ' || SQLERRM);
        RAISE;
END GENERATE_STOCK_ALERTS;
/

-- Example Execution Block:
/*
SET SERVEROUTPUT ON;
DECLARE
    v_created  NUMBER;
    v_resolved NUMBER;
BEGIN
    GENERATE_STOCK_ALERTS(
        p_warehouse_filter => NULL,
        p_alerts_created   => v_created,
        p_alerts_resolved  => v_resolved
    );
    DBMS_OUTPUT.PUT_LINE('Alerts Created: ' || v_created || ' | Resolved: ' || v_resolved);
END;
/
*/
