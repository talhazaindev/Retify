CREATE TABLE pos_transactions (
    txn_id VARCHAR(12) PRIMARY KEY,
    store_code VARCHAR(32),
    register_id VARCHAR(16),
    gross_amount DECIMAL(10,2),
    currency CHAR(3),
    payload JSON
);
ALTER TABLE pos_transactions ADD COLUMN loyalty_ref VARCHAR(20);
ALTER TABLE pos_transactions ADD COLUMN gross_amount TEXT;

INSERT INTO pos_transactions VALUES ('TXN0000','DXB-Downtown','Till-07',91.82,'EUR','{"sku": "COLA-500", "qty": 3}', 'LOY0', '91.82PKR');
INSERT INTO pos_transactions VALUES ('TXN0001','DEL-SN16','Till-07',144.12,'USD','{"sku": "SUGAR-1KG", "qty": 3}', 'LOY1', '144.12');
INSERT INTO pos_transactions VALUES ('TXN0002','Outlet_02','Till-07',138.58,'PKR','{"sku": "FACE-CRM", "qty": 6}', 'LOY2', '138.58');
INSERT INTO pos_transactions VALUES ('TXN0003','Outlet_02','POS-B',114.75,'PKR','{"sku": "SHMP-HERB", "qty": 5}', 'LOY3', '114.75PKR');
INSERT INTO pos_transactions VALUES ('TXN0004','Karachi-KHI5','Till-07',131.11,'PKR','{"sku": "LAYS-CRV", "qty": 1}', 'LOY4', '131.11');
INSERT INTO pos_transactions VALUES ('TXN0005','Karachi-KHI5','Till-07',95.79,'USD','{"sku": "BIS-OATS", "qty": 2}', 'LOY0', '95.79');
INSERT INTO pos_transactions VALUES ('TXN0006','NYC-Midtown','POS-1',48.03,'AED','{"sku": "FACE-CRM", "qty": 3}', 'LOY1', '48.03USD');
INSERT INTO pos_transactions VALUES ('TXN0007','Lahore-Cantt','POS-1',25.52,'EUR','{"sku": "SUGAR-1KG", "qty": 5}', 'LOY2', '25.52');
INSERT INTO pos_transactions VALUES ('TXN0008','LHR-Flagship','POS-B',72.12,'EUR','{"sku": "HUMMUS-PK", "qty": 6}', 'LOY3', '72.12');
INSERT INTO pos_transactions VALUES ('TXN0009','LHR-Flagship','Till-07',6.42,'USD','{"sku": "FACE-CRM", "qty": 2}', 'LOY4', '6.42USD');
INSERT INTO pos_transactions VALUES ('TXN0010','Outlet_02','Till-07',50.22,'AED','{"sku": "SUGAR-1KG", "qty": 2}', 'LOY0', '50.22');
INSERT INTO pos_transactions VALUES ('TXN0011','LHR-Flagship','POS-A',18.73,'AED','{"sku": "BIS-OATS", "qty": 5}', 'LOY1', '18.73');
INSERT INTO pos_transactions VALUES ('TXN0012','STR-001','POS-B',97.27,'AED','{"sku": "SUGAR-1KG", "qty": 3}', 'LOY2', '97.27PKR');
INSERT INTO pos_transactions VALUES ('TXN0013','NYC-Midtown','POS-1',124.01,'EUR','{"sku": "FACE-CRM", "qty": 5}', 'LOY3', '124.01');
INSERT INTO pos_transactions VALUES ('TXN0014','LHR-Flagship','POS-A',140.47,'PKR','{"sku": "SUGAR-1KG", "qty": 1}', 'LOY4', '140.47');
INSERT INTO pos_transactions VALUES ('TXN0015','Outlet_02','POS-B',45.6,'EUR','{"sku": "TEA-MASALA", "qty": 5}', 'LOY0', '45.6PKR');
INSERT INTO pos_transactions VALUES ('TXN0016','DEL-SN16','POS-B',88.47,'PKR','{"sku": "TEA-MASALA", "qty": 6}', 'LOY1', '88.47');
INSERT INTO pos_transactions VALUES ('TXN0017','Outlet_02','POS-B',5.39,'PKR','{"sku": "SUGAR-1KG", "qty": 2}', 'LOY2', '5.39');
INSERT INTO pos_transactions VALUES ('TXN0018','Outlet_02','POS-A',28.9,'PKR','{"sku": "COLA-500", "qty": 3}', 'LOY3', '28.9PKR');
INSERT INTO pos_transactions VALUES ('TXN0019','NYC-Midtown','POS-A',66.68,'PKR','{"sku": "BIS-OATS", "qty": 3}', 'LOY4', '66.68');
INSERT INTO pos_transactions VALUES ('TXN0020','DEL-SN16','POS-1',86.22,'AED','{"sku": "FACE-CRM", "qty": 4}', 'LOY0', '86.22');
INSERT INTO pos_transactions VALUES ('TXN0021','Outlet_02','POS-B',126.6,'PKR','{"sku": "HUMMUS-PK", "qty": 5}', 'LOY1', '126.6PKR');
INSERT INTO pos_transactions VALUES ('TXN0022','DEL-SN16','Till-07',108.15,'AED','{"sku": "FACE-CRM", "qty": 5}', 'LOY2', '108.15');
INSERT INTO pos_transactions VALUES ('TXN0023','Lahore-Cantt','POS-B',104.38,'USD','{"sku": "FACE-CRM", "qty": 6}', 'LOY3', '104.38');
INSERT INTO pos_transactions VALUES ('TXN0024','Lahore-Cantt','Till-07',130.59,'PKR','{"sku": "BIS-OATS", "qty": 6}', 'LOY4', '130.59USD');
INSERT INTO pos_transactions VALUES ('TXN0025','STR-001','POS-B',60.46,'EUR','{"sku": "SHMP-HERB", "qty": 6}', 'LOY0', '60.46');
INSERT INTO pos_transactions VALUES ('TXN0026','NYC-Midtown','POS-1',57.34,'USD','{"sku": "SUGAR-1KG", "qty": 1}', 'LOY1', '57.34');
INSERT INTO pos_transactions VALUES ('TXN0027','STR-001','POS-1',137.1,'USD','{"sku": "TEA-MASALA", "qty": 5}', 'LOY2', '137.1PKR');
INSERT INTO pos_transactions VALUES ('TXN0028','NYC-Midtown','POS-1',98.04,'USD','{"sku": "FACE-CRM", "qty": 1}', 'LOY3', '98.04');
INSERT INTO pos_transactions VALUES ('TXN0029','DEL-SN16','Till-07',145.82,'EUR','{"sku": "COLA-500", "qty": 6}', 'LOY4', '145.82');
INSERT INTO pos_transactions VALUES ('TXN0030','Lahore-Cantt','POS-A',30.2,'PKR','{"sku": "LAYS-CRV", "qty": 1}', 'LOY0', '30.2USD');
INSERT INTO pos_transactions VALUES ('TXN0031','Karachi-KHI5','POS-A',131.28,'USD','{"sku": "SHMP-HERB", "qty": 1}', 'LOY1', '131.28');
INSERT INTO pos_transactions VALUES ('TXN0032','Outlet_02','POS-1',69.29,'PKR','{"sku": "COLA-500", "qty": 3}', 'LOY2', '69.29');
INSERT INTO pos_transactions VALUES ('TXN0033','Lahore-Cantt','POS-B',99.99,'AED','{"sku": "COLA-500", "qty": 3}', 'LOY3', '99.99USD');
INSERT INTO pos_transactions VALUES ('TXN0034','STR-001','POS-A',141.38,'PKR','{"sku": "FACE-CRM", "qty": 4}', 'LOY4', '141.38');
INSERT INTO pos_transactions VALUES ('TXN0035','NYC-Midtown','POS-A',124.63,'PKR','{"sku": "SHMP-HERB", "qty": 6}', 'LOY0', '124.63');
INSERT INTO pos_transactions VALUES ('TXN0036','DXB-Downtown','Till-07',69.29,'PKR','{"sku": "TEA-MASALA", "qty": 5}', 'LOY1', '69.29USD');
INSERT INTO pos_transactions VALUES ('TXN0037','Lahore-Cantt','Till-07',50.12,'USD','{"sku": "HUMMUS-PK", "qty": 1}', 'LOY2', '50.12');
INSERT INTO pos_transactions VALUES ('TXN0038','Outlet_02','POS-A',87.1,'PKR','{"sku": "BIS-OATS", "qty": 1}', 'LOY3', '87.1');
INSERT INTO pos_transactions VALUES ('TXN0039','STR-001','POS-B',110.78,'USD','{"sku": "SHMP-HERB", "qty": 3}', 'LOY4', '110.78USD');
INSERT INTO pos_transactions VALUES ('TXN0040','DXB-Downtown','POS-1',97.5,'PKR','{"sku": "BIS-OATS", "qty": 1}', 'LOY0', '97.5');
INSERT INTO pos_transactions VALUES ('TXN0041','STR-001','Till-07',113.37,'AED','{"sku": "SHMP-HERB", "qty": 3}', 'LOY1', '113.37');
INSERT INTO pos_transactions VALUES ('TXN0042','Lahore-Cantt','Till-07',30.81,'PKR','{"sku": "SHMP-HERB", "qty": 5}', 'LOY2', '30.81USD');
INSERT INTO pos_transactions VALUES ('TXN0043','NYC-Midtown','POS-1',44.56,'EUR','{"sku": "SUGAR-1KG", "qty": 2}', 'LOY3', '44.56');
INSERT INTO pos_transactions VALUES ('TXN0044','Lahore-Cantt','POS-1',43.36,'EUR','{"sku": "BIS-OATS", "qty": 3}', 'LOY4', '43.36');
INSERT INTO pos_transactions VALUES ('TXN0045','Karachi-KHI5','POS-B',125.28,'PKR','{"sku": "SHMP-HERB", "qty": 1}', 'LOY0', '125.28PKR');
INSERT INTO pos_transactions VALUES ('TXN0046','Lahore-Cantt','POS-1',55.3,'USD','{"sku": "TEA-MASALA", "qty": 2}', 'LOY1', '55.3');
INSERT INTO pos_transactions VALUES ('TXN0047','DXB-Downtown','Till-07',79.42,'AED','{"sku": "SUGAR-1KG", "qty": 3}', 'LOY2', '79.42');
INSERT INTO pos_transactions VALUES ('TXN0048','LHR-Flagship','Till-07',9.56,'PKR','{"sku": "LAYS-CRV", "qty": 5}', 'LOY3', '9.56PKR');
INSERT INTO pos_transactions VALUES ('TXN0049','Karachi-KHI5','POS-A',90.09,'AED','{"sku": "HUMMUS-PK", "qty": 5}', 'LOY4', '90.09');
INSERT INTO pos_transactions VALUES ('TXN0050','LHR-Flagship','Till-07',106.69,'EUR','{"sku": "HUMMUS-PK", "qty": 1}', 'LOY0', '106.69');
INSERT INTO pos_transactions VALUES ('TXN0051','Lahore-Cantt','POS-1',53.53,'PKR','{"sku": "LAYS-CRV", "qty": 2}', 'LOY1', '53.53PKR');
INSERT INTO pos_transactions VALUES ('TXN0052','DEL-SN16','Till-07',84.28,'EUR','{"sku": "COLA-500", "qty": 4}', 'LOY2', '84.28');
INSERT INTO pos_transactions VALUES ('TXN0053','Lahore-Cantt','POS-1',73.67,'EUR','{"sku": "SUGAR-1KG", "qty": 3}', 'LOY3', '73.67');
INSERT INTO pos_transactions VALUES ('TXN0054','DXB-Downtown','POS-A',103.39,'EUR','{"sku": "TEA-MASALA", "qty": 1}', 'LOY4', '103.39PKR');
