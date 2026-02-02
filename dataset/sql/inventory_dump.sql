CREATE TABLE inventory_snap (
    sku TEXT,
    location TEXT,
    qty INT,
    uom VARCHAR(10)
);
ALTER TABLE inventory_snap ADD COLUMN qty VARCHAR(20);

INSERT INTO inventory_snap VALUES ('SHMP-HERB','NYC-Midtown',61,'ea','12');
INSERT INTO inventory_snap VALUES ('BIS-OATS','DEL-SN16',245,'kg','twelve');
INSERT INTO inventory_snap VALUES ('BIS-OATS','DXB-Downtown',810,'ea','12kg');
INSERT INTO inventory_snap VALUES ('LAYS-CRV','Lahore-Cantt',888,'ea','12');
INSERT INTO inventory_snap VALUES ('BIS-OATS','Outlet_02',2,'kg','12');
INSERT INTO inventory_snap VALUES ('FACE-CRM','DEL-SN16',877,'ctn','12');
INSERT INTO inventory_snap VALUES ('FACE-CRM','NYC-Midtown',899,'kg','twelve');
INSERT INTO inventory_snap VALUES ('LAYS-CRV','STR-001',444,'ctn','twelve');
INSERT INTO inventory_snap VALUES ('COLA-500','NYC-Midtown',826,'ctn','twelve');
INSERT INTO inventory_snap VALUES ('COLA-500','Lahore-Cantt',404,'kg','twelve');
INSERT INTO inventory_snap VALUES ('BIS-OATS','Karachi-KHI5',801,'ea','12');
INSERT INTO inventory_snap VALUES ('SHMP-HERB','NYC-Midtown',771,'kg','12');
INSERT INTO inventory_snap VALUES ('SHMP-HERB','Lahore-Cantt',417,'kg','12kg');
INSERT INTO inventory_snap VALUES ('SHMP-HERB','DXB-Downtown',809,'ctn','12');
INSERT INTO inventory_snap VALUES ('TEA-MASALA','Outlet_02',332,'kg','twelve');
INSERT INTO inventory_snap VALUES ('LAYS-CRV','DEL-SN16',721,'ctn','12');
INSERT INTO inventory_snap VALUES ('TEA-MASALA','Lahore-Cantt',297,'kg','12kg');
INSERT INTO inventory_snap VALUES ('HUMMUS-PK','DEL-SN16',711,'ctn','twelve');
INSERT INTO inventory_snap VALUES ('TEA-MASALA','STR-001',774,'ea','12');
INSERT INTO inventory_snap VALUES ('TEA-MASALA','STR-001',221,'ctn','twelve');
INSERT INTO inventory_snap VALUES ('HUMMUS-PK','NYC-Midtown',309,'kg','12');
INSERT INTO inventory_snap VALUES ('TEA-MASALA','DEL-SN16',725,'ctn','twelve');
INSERT INTO inventory_snap VALUES ('TEA-MASALA','LHR-Flagship',756,'kg','12');
INSERT INTO inventory_snap VALUES ('SHMP-HERB','NYC-Midtown',874,'ctn','12kg');
INSERT INTO inventory_snap VALUES ('SUGAR-1KG','STR-001',866,'ea','twelve');
INSERT INTO inventory_snap VALUES ('TEA-MASALA','LHR-Flagship',593,'ea','12kg');
INSERT INTO inventory_snap VALUES ('HUMMUS-PK','Karachi-KHI5',483,'kg','12');
INSERT INTO inventory_snap VALUES ('HUMMUS-PK','LHR-Flagship',596,'kg','12kg');
INSERT INTO inventory_snap VALUES ('HUMMUS-PK','Karachi-KHI5',881,'ctn','twelve');
INSERT INTO inventory_snap VALUES ('SHMP-HERB','DEL-SN16',174,'ctn','12kg');
INSERT INTO inventory_snap VALUES ('COLA-500','Outlet_02',345,'ea','12kg');
INSERT INTO inventory_snap VALUES ('SUGAR-1KG','DXB-Downtown',148,'ctn','twelve');
INSERT INTO inventory_snap VALUES ('LAYS-CRV','DXB-Downtown',360,'ctn','12kg');
INSERT INTO inventory_snap VALUES ('COLA-500','DXB-Downtown',754,'ea','12kg');
INSERT INTO inventory_snap VALUES ('COLA-500','Karachi-KHI5',636,'ea','12kg');
INSERT INTO inventory_snap VALUES ('LAYS-CRV','NYC-Midtown',561,'kg','twelve');
INSERT INTO inventory_snap VALUES ('LAYS-CRV','STR-001',452,'kg','twelve');
INSERT INTO inventory_snap VALUES ('SUGAR-1KG','DXB-Downtown',257,'kg','12');
INSERT INTO inventory_snap VALUES ('SUGAR-1KG','DXB-Downtown',701,'kg','12kg');
INSERT INTO inventory_snap VALUES ('SHMP-HERB','STR-001',618,'ctn','twelve');
INSERT INTO inventory_snap VALUES ('TEA-MASALA','Outlet_02',755,'ea','twelve');
INSERT INTO inventory_snap VALUES ('LAYS-CRV','LHR-Flagship',530,'ctn','12');
INSERT INTO inventory_snap VALUES ('SUGAR-1KG','DXB-Downtown',244,'kg','twelve');
INSERT INTO inventory_snap VALUES ('BIS-OATS','DEL-SN16',95,'kg','12');
INSERT INTO inventory_snap VALUES ('HUMMUS-PK','Outlet_02',196,'ctn','12');
INSERT INTO inventory_snap VALUES ('BIS-OATS','Outlet_02',482,'ea','12');
INSERT INTO inventory_snap VALUES ('SUGAR-1KG','DEL-SN16',302,'kg','12');
INSERT INTO inventory_snap VALUES ('FACE-CRM','Outlet_02',732,'ctn','twelve');
INSERT INTO inventory_snap VALUES ('SUGAR-1KG','DEL-SN16',-5,'ctn','12kg');
INSERT INTO inventory_snap VALUES ('TEA-MASALA','DEL-SN16',641,'ea','12kg');
INSERT INTO inventory_snap VALUES ('BIS-OATS','NYC-Midtown',655,'ctn','12kg');
INSERT INTO inventory_snap VALUES ('SUGAR-1KG','Lahore-Cantt',276,'kg','twelve');
INSERT INTO inventory_snap VALUES ('TEA-MASALA','DEL-SN16',109,'ea','12kg');
INSERT INTO inventory_snap VALUES ('COLA-500','Lahore-Cantt',516,'ctn','12kg');
INSERT INTO inventory_snap VALUES ('SHMP-HERB','LHR-Flagship',62,'ctn','twelve');
INSERT INTO inventory_snap VALUES ('TEA-MASALA','Outlet_02',877,'ctn','12kg');
INSERT INTO inventory_snap VALUES ('SHMP-HERB','DXB-Downtown',792,'ea','12');
INSERT INTO inventory_snap VALUES ('SUGAR-1KG','NYC-Midtown',508,'ctn','12kg');
