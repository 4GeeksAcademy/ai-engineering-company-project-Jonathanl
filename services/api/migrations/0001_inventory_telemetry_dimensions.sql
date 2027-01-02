-- Additive inventory telemetry schema migration (PostgreSQL).
-- REVIEW/EXECUTE MANUALLY in the target environment after backup and approval.
-- This file is intentionally not executed by the application or this change.

BEGIN;

ALTER TABLE asset
    ADD COLUMN product_id VARCHAR NULL,
    ADD COLUMN product_category VARCHAR NULL,
    ADD COLUMN programme_id VARCHAR NULL,
    ADD COLUMN minimum_stock INTEGER NULL;

ALTER TABLE assetentry
    ADD COLUMN supplier_id VARCHAR NULL,
    ADD COLUMN unit_cost DOUBLE PRECISION NULL;

CREATE UNIQUE INDEX ix_asset_product_id ON asset (product_id);
CREATE INDEX ix_assetentry_supplier_id ON assetentry (supplier_id);

ALTER TABLE asset
    ADD CONSTRAINT ck_asset_minimum_stock_positive
    CHECK (minimum_stock IS NULL OR minimum_stock >= 1);

COMMIT;

-- Existing rows intentionally remain NULL. Assign stable UUID product IDs and
-- business-approved category/programme/minimum values through the explicit UI;
-- do not infer or backfill those dimensions from names, SKUs, or legacy rows.
-- supplier_id/unit_cost remain NULL on historical entries unless verified.
