CREATE TABLE crm_contacts (
    crm_id VARCHAR(20) PRIMARY KEY,
    full_name VARCHAR(80),
    email VARCHAR(60),
    phone VARCHAR(30)
);
ALTER TABLE crm_contacts ADD COLUMN metadata JSON;
ALTER TABLE crm_contacts DROP COLUMN email;

INSERT INTO crm_contacts VALUES ('CRM-00000','Fátima','','None','{"tier": "SILVER", "duplicate": true}');
INSERT INTO crm_contacts VALUES ('CRM-00001','Fátima','','+92300725843','{"tier": "VIP", "duplicate": true}');
INSERT INTO crm_contacts VALUES ('CRM-00002','张伟','None','+92300449330','{"tier": "GOLD", "duplicate": true}');
INSERT INTO crm_contacts VALUES ('CRM-00003','Fátima','','+971553708','{"tier": "SILVER", "duplicate": true}');
INSERT INTO crm_contacts VALUES ('CRM-00004','Fátima','contact@example.com','+92300415917','{"tier": "SILVER", "duplicate": true}');
INSERT INTO crm_contacts VALUES ('CRM-00005','Ali','','+92300194546','{"tier": "VIP", "duplicate": false}');
INSERT INTO crm_contacts VALUES ('CRM-00006','Fátima','','+92300267069','{"tier": "GOLD", "duplicate": false}');
INSERT INTO crm_contacts VALUES ('CRM-00007','Ali','','+971557165','{"tier": "VIP", "duplicate": true}');
INSERT INTO crm_contacts VALUES ('CRM-00008','张伟','','+92300234744','{"tier": "GOLD", "duplicate": false}');
INSERT INTO crm_contacts VALUES ('CRM-00009','张伟','None','None','{"tier": "GOLD", "duplicate": true}');
INSERT INTO crm_contacts VALUES ('CRM-00010','Fátima','','+92300802416','{"tier": "VIP", "duplicate": true}');
INSERT INTO crm_contacts VALUES ('CRM-00011','Ali','','None','{"tier": "SILVER", "duplicate": false}');
INSERT INTO crm_contacts VALUES ('CRM-00012','Fátima','None','+971553262','{"tier": "SILVER", "duplicate": true}');
INSERT INTO crm_contacts VALUES ('CRM-00013','سعد','','+971552521','{"tier": "GOLD", "duplicate": true}');
INSERT INTO crm_contacts VALUES ('CRM-00014','Ali','contact@example.com','+971556096','{"tier": "VIP", "duplicate": false}');
INSERT INTO crm_contacts VALUES ('CRM-00015','سعد','','+92300542223','{"tier": "GOLD", "duplicate": true}');
INSERT INTO crm_contacts VALUES ('CRM-00016','Fátima','contact@example.com','None','{"tier": "GOLD", "duplicate": true}');
INSERT INTO crm_contacts VALUES ('CRM-00017','Ali','','+971559306','{"tier": "VIP", "duplicate": false}');
INSERT INTO crm_contacts VALUES ('CRM-00018','سعد','','+971557581','{"tier": "SILVER", "duplicate": false}');
INSERT INTO crm_contacts VALUES ('CRM-00019','سعد','','None','{"tier": "GOLD", "duplicate": false}');
INSERT INTO crm_contacts VALUES ('CRM-00020','سعد','None','+971559765','{"tier": "SILVER", "duplicate": true}');
INSERT INTO crm_contacts VALUES ('CRM-00021','Ali','None','None','{"tier": "SILVER", "duplicate": true}');
INSERT INTO crm_contacts VALUES ('CRM-00022','سعد','','+92300841935','{"tier": "VIP", "duplicate": false}');
INSERT INTO crm_contacts VALUES ('CRM-00023','سعد','contact@example.com','+92300587339','{"tier": "SILVER", "duplicate": false}');
INSERT INTO crm_contacts VALUES ('CRM-00024','张伟','','+971557050','{"tier": "GOLD", "duplicate": false}');
INSERT INTO crm_contacts VALUES ('CRM-00025','سعد','contact@example.com','+92300669113','{"tier": "GOLD", "duplicate": false}');
INSERT INTO crm_contacts VALUES ('CRM-00026','Ali','contact@example.com','+971556318','{"tier": "VIP", "duplicate": true}');
INSERT INTO crm_contacts VALUES ('CRM-00027','Fátima','','None','{"tier": "VIP", "duplicate": false}');
INSERT INTO crm_contacts VALUES ('CRM-00028','سعد','contact@example.com','+92300188129','{"tier": "SILVER", "duplicate": true}');
INSERT INTO crm_contacts VALUES ('CRM-00029','سعد','','+971556658','{"tier": "VIP", "duplicate": true}');
INSERT INTO crm_contacts VALUES ('CRM-00030','Ali','contact@example.com','+971556350','{"tier": "SILVER", "duplicate": true}');
INSERT INTO crm_contacts VALUES ('CRM-00031','سعد','','+971552290','{"tier": "VIP", "duplicate": false}');
INSERT INTO crm_contacts VALUES ('CRM-00032','سعد','','None','{"tier": "GOLD", "duplicate": true}');
INSERT INTO crm_contacts VALUES ('CRM-00033','Fátima','contact@example.com','None','{"tier": "GOLD", "duplicate": false}');
INSERT INTO crm_contacts VALUES ('CRM-00034','Fátima','None','+971551800','{"tier": "VIP", "duplicate": false}');
INSERT INTO crm_contacts VALUES ('CRM-00035','سعد','','+971554042','{"tier": "VIP", "duplicate": true}');
INSERT INTO crm_contacts VALUES ('CRM-00036','Fátima','contact@example.com','+971555668','{"tier": "SILVER", "duplicate": false}');
INSERT INTO crm_contacts VALUES ('CRM-00037','张伟','contact@example.com','None','{"tier": "SILVER", "duplicate": false}');
INSERT INTO crm_contacts VALUES ('CRM-00038','Ali','','+92300728180','{"tier": "SILVER", "duplicate": true}');
INSERT INTO crm_contacts VALUES ('CRM-00039','سعد','None','+92300440377','{"tier": "VIP", "duplicate": false}');
INSERT INTO crm_contacts VALUES ('CRM-00040','Ali','None','None','{"tier": "GOLD", "duplicate": false}');
INSERT INTO crm_contacts VALUES ('CRM-00041','سعد','','+971556237','{"tier": "GOLD", "duplicate": true}');
INSERT INTO crm_contacts VALUES ('CRM-00042','سعد','None','None','{"tier": "VIP", "duplicate": true}');
INSERT INTO crm_contacts VALUES ('CRM-00043','سعد','','None','{"tier": "VIP", "duplicate": true}');
INSERT INTO crm_contacts VALUES ('CRM-00044','张伟','None','+92300462072','{"tier": "VIP", "duplicate": false}');
INSERT INTO crm_contacts VALUES ('CRM-00045','Ali','','+971556166','{"tier": "VIP", "duplicate": false}');
INSERT INTO crm_contacts VALUES ('CRM-00046','سعد','contact@example.com','None','{"tier": "GOLD", "duplicate": false}');
INSERT INTO crm_contacts VALUES ('CRM-00047','Fátima','contact@example.com','None','{"tier": "VIP", "duplicate": false}');
INSERT INTO crm_contacts VALUES ('CRM-00048','Ali','','+971553157','{"tier": "VIP", "duplicate": true}');
INSERT INTO crm_contacts VALUES ('CRM-00049','Fátima','','+92300328909','{"tier": "VIP", "duplicate": false}');
INSERT INTO crm_contacts VALUES ('CRM-00050','Fátima','contact@example.com','None','{"tier": "GOLD", "duplicate": false}');
INSERT INTO crm_contacts VALUES ('CRM-00051','张伟','','+971555569','{"tier": "GOLD", "duplicate": true}');
INSERT INTO crm_contacts VALUES ('CRM-00052','سعد','None','+971559724','{"tier": "SILVER", "duplicate": false}');
INSERT INTO crm_contacts VALUES ('CRM-00053','张伟','','+92300400189','{"tier": "SILVER", "duplicate": false}');
INSERT INTO crm_contacts VALUES ('CRM-00054','Ali','contact@example.com','+971556473','{"tier": "VIP", "duplicate": true}');
INSERT INTO crm_contacts VALUES ('CRM-00055','Ali','','+971557850','{"tier": "GOLD", "duplicate": true}');
INSERT INTO crm_contacts VALUES ('CRM-00056','سعد','None','None','{"tier": "VIP", "duplicate": true}');
INSERT INTO crm_contacts VALUES ('CRM-00057','Ali','contact@example.com','+92300440808','{"tier": "VIP", "duplicate": false}');
INSERT INTO crm_contacts VALUES ('CRM-00058','Fátima','','None','{"tier": "VIP", "duplicate": true}');
INSERT INTO crm_contacts VALUES ('CRM-00059','张伟','','+92300486991','{"tier": "GOLD", "duplicate": true}');
