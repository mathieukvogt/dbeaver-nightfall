-- sample query to show the editor colours
/* block comment */

SELECT
    c.customer_id,
    UPPER(c.first_name)        AS first_name,
    COUNT(o.order_id)          AS order_count,
    SUM(o.total_amount)        AS total,
    CAST(o.created_at AS DATE) AS order_day
FROM public.customers AS c
    INNER JOIN public.orders AS o ON o.customer_id = c.customer_id
WHERE c.status = 'active'
    AND o.total_amount > 1250.75
    AND o.created_at BETWEEN '2026-01-01' AND '2026-08-31'
    AND c.country_code IN ('CH', 'DE', 'FR')
    AND c.deleted_at IS NULL
GROUP BY c.customer_id, c.first_name, order_day
HAVING COUNT(o.order_id) >= 3
ORDER BY total DESC
LIMIT 100;

CREATE TABLE audit_log (
    id          BIGINT       NOT NULL PRIMARY KEY,
    payload     JSONB        DEFAULT '{}',
    is_active   BOOLEAN      NOT NULL DEFAULT TRUE,
    ratio       NUMERIC(10,4),
    created_at  TIMESTAMPTZ  DEFAULT NOW()
);

UPDATE audit_log SET is_active = FALSE WHERE id = :param_id;
