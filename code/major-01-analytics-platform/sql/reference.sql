-- reference.sql - ShopNest's reference data, in its own "ref" schema of shopnest_dw (Azure SQL).
-- Small, slowly changing lists that people look after: products, cities, managers and targets.
-- Safe to run again: it rebuilds the ref schema only. N1's tables are not touched.

DROP TABLE IF EXISTS ref.targets;
DROP TABLE IF EXISTS ref.region_managers;
DROP TABLE IF EXISTS ref.cities;
DROP TABLE IF EXISTS ref.products;
GO
IF SCHEMA_ID('ref') IS NULL EXEC ('CREATE SCHEMA ref');
GO

CREATE TABLE ref.products (
    product_id      VARCHAR(10)  NOT NULL CONSTRAINT pk_ref_products PRIMARY KEY,
    product_name    VARCHAR(100) NOT NULL,
    category        VARCHAR(50)  NOT NULL,
    list_price_inr  INT          NOT NULL
);
CREATE TABLE ref.cities (
    city            VARCHAR(50)  NOT NULL CONSTRAINT pk_ref_cities PRIMARY KEY,
    state           VARCHAR(50)  NOT NULL,
    region          VARCHAR(20)  NOT NULL
);
CREATE TABLE ref.region_managers (          -- row-level security in the semantic model reads this
    manager_email   VARCHAR(200) NOT NULL,
    region          VARCHAR(20)  NOT NULL,
    CONSTRAINT pk_ref_region_managers PRIMARY KEY (manager_email, region)
);
CREATE TABLE ref.targets (                  -- one row per region per month
    month_start     DATE         NOT NULL,
    region          VARCHAR(20)  NOT NULL,
    target_inr      INT          NOT NULL,
    CONSTRAINT pk_ref_targets PRIMARY KEY (month_start, region)
);
GO

INSERT INTO ref.products (product_id, product_name, category, list_price_inr) VALUES
    ('P001', 'Cast Iron Tawa 28 cm', 'Kitchen', 899),
    ('P002', 'Copper Water Bottle 1 L', 'Kitchen', 749),
    ('P003', 'Glass Storage Jar Set of 3', 'Kitchen', 549),
    ('P004', 'Steel Pressure Cooker 5 L', 'Kitchen', 2199),
    ('P005', 'Non-stick Kadai 24 cm', 'Kitchen', 1149),
    ('P006', 'Bamboo Chopping Board', 'Kitchen', 399),
    ('P007', 'Microfibre Cloths Pack of 6', 'Cleaning', 299),
    ('P008', 'Spin Mop with Bucket', 'Cleaning', 1299),
    ('P009', 'Toilet Brush with Holder', 'Cleaning', 249),
    ('P010', 'Laundry Basket Foldable', 'Cleaning', 599),
    ('P011', 'Cotton Bedsheet Double', 'Bedroom', 1099),
    ('P012', 'Memory Foam Pillow', 'Bedroom', 1499),
    ('P013', 'Blackout Curtains 7 ft', 'Bedroom', 1399),
    ('P014', 'Wooden Bedside Lamp', 'Bedroom', 999),
    ('P015', 'Ceramic Dinner Set 18 pc', 'Dining', 2499),
    ('P016', 'Steel Thali Set of 4', 'Dining', 1299),
    ('P017', 'Glass Tumblers Set of 6', 'Dining', 449),
    ('P018', 'Cotton Table Runner', 'Dining', 349),
    ('P019', 'LED Desk Lamp', 'Decor', 1199),
    ('P020', 'Indoor Plant Pot Set', 'Decor', 699);

INSERT INTO ref.cities (city, state, region) VALUES
    ('Noida', 'Uttar Pradesh', 'North'), ('Delhi', 'Delhi', 'North'), ('Gurugram', 'Haryana', 'North'),
    ('Jaipur', 'Rajasthan', 'North'), ('Mumbai', 'Maharashtra', 'West'), ('Pune', 'Maharashtra', 'West'),
    ('Bengaluru', 'Karnataka', 'South'), ('Hyderabad', 'Telangana', 'South'), ('Chennai', 'Tamil Nadu', 'South'),
    ('Kolkata', 'West Bengal', 'East');

INSERT INTO ref.region_managers (manager_email, region) VALUES
    ('north.manager@example.com', 'North'), ('south.manager@example.com', 'South'),
    ('west.manager@example.com', 'West'), ('east.manager@example.com', 'East'),
    ('sales.head@example.com', 'North'), ('sales.head@example.com', 'South'),      -- the head of sales has four rows
    ('sales.head@example.com', 'West'), ('sales.head@example.com', 'East');

INSERT INTO ref.targets (month_start, region, target_inr) VALUES
    ('2027-01-01', 'North', 1550000), ('2027-01-01', 'South', 1650000), ('2027-01-01', 'West', 1300000), ('2027-01-01', 'East', 250000),
    ('2027-02-01', 'North', 1500000), ('2027-02-01', 'South', 1550000), ('2027-02-01', 'West', 1200000), ('2027-02-01', 'East', 225000),
    ('2027-03-01', 'North', 1650000), ('2027-03-01', 'South', 1750000), ('2027-03-01', 'West', 1350000), ('2027-03-01', 'East', 250000);
GO
