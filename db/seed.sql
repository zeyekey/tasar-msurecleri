-- Seed data for the prototype. Rules come from the analysis report (SG-SÜR-02..09)
-- and were confirmed in the expert calls A1 and A2 on 09.12.2026 (SG-SÜR-09 by A1).
-- Calendar dates cross-checked on 29.12.2026 against Diyanet, Resmi Tatil Günleri.
-- This is not confirmation of procedural rules on half-days or Saturdays.

INSERT INTO rule_set (rule_set_id, version, status, reviewed_by, reviewed_on, note) VALUES
    (1, '2026.12-A', 'published', 'A1, A2', '2026-12-09',
     'Prototype rule set from the analysis phase (SG-SÜR-02..09).');

INSERT INTO deadline_rule (rule_id, rule_set_id, code, document_type, action,
    period_value, period_unit, authority, judicial_recess_applies, legal_basis,
    valid_from, valid_to) VALUES
    (1, 1, 'SG-SÜR-02', 'GENERAL_PAYMENT_ORDER', 'Ödeme emrine itiraz',
     7, 'day', 'İcra dairesi', 0, 'İİK m. 62', '2026-01-01', NULL),
    (2, 1, 'SG-SÜR-09', 'BILL_PAYMENT_ORDER', 'Ödeme emrine itiraz (kambiyo senedi)',
     5, 'day', 'İcra mahkemesi', 0, 'İİK m. 168', '2026-01-01', NULL),
    (3, 1, 'SG-SÜR-05', 'CIVIL_JUDGMENT', 'İstinaf başvurusu',
     2, 'week', 'Kararı veren mahkeme (dilekçe başka bir yer mahkemesine de verilebilir; dosyayı bölge adliye mahkemesi inceler)', 1,
     'HMK m. 343, 345', '2026-01-01', NULL);

INSERT INTO judicial_recess (recess_id, start_month_day, end_month_day, extension_days,
    legal_basis, valid_from, valid_to) VALUES
    (1, '07-20', '08-31', 7, 'HMK m. 102-104', '2026-01-01', NULL);

INSERT INTO holiday (holiday_date, name, kind, half_day, source) VALUES
    -- 2026
    ('2026-01-01', 'Yılbaşı', 'national', 0, '2429 s. Kanun'),
    ('2026-03-19', 'Ramazan Bayramı arifesi', 'religious', 1, 'Diyanet resmî tatil takvimi'),
    ('2026-03-20', 'Ramazan Bayramı 1. gün', 'religious', 0, 'Diyanet resmî tatil takvimi'),
    ('2026-03-21', 'Ramazan Bayramı 2. gün', 'religious', 0, 'Diyanet resmî tatil takvimi'),
    ('2026-03-22', 'Ramazan Bayramı 3. gün', 'religious', 0, 'Diyanet resmî tatil takvimi'),
    ('2026-04-23', 'Ulusal Egemenlik ve Çocuk Bayramı', 'national', 0, '2429 s. Kanun'),
    ('2026-05-01', 'Emek ve Dayanışma Günü', 'national', 0, '2429 s. Kanun'),
    ('2026-05-19', 'Atatürk''ü Anma, Gençlik ve Spor Bayramı', 'national', 0, '2429 s. Kanun'),
    ('2026-05-26', 'Kurban Bayramı arifesi', 'religious', 1, 'Diyanet resmî tatil takvimi'),
    ('2026-05-27', 'Kurban Bayramı 1. gün', 'religious', 0, 'Diyanet resmî tatil takvimi'),
    ('2026-05-28', 'Kurban Bayramı 2. gün', 'religious', 0, 'Diyanet resmî tatil takvimi'),
    ('2026-05-29', 'Kurban Bayramı 3. gün', 'religious', 0, 'Diyanet resmî tatil takvimi'),
    ('2026-05-30', 'Kurban Bayramı 4. gün', 'religious', 0, 'Diyanet resmî tatil takvimi'),
    ('2026-07-15', 'Demokrasi ve Millî Birlik Günü', 'national', 0, '2429 s. Kanun'),
    ('2026-08-30', 'Zafer Bayramı', 'national', 0, '2429 s. Kanun'),
    ('2026-10-28', 'Cumhuriyet Bayramı arifesi', 'national', 1, '2429 s. Kanun'),
    ('2026-10-29', 'Cumhuriyet Bayramı', 'national', 0, '2429 s. Kanun'),
    -- 2027
    ('2027-01-01', 'Yılbaşı', 'national', 0, '2429 s. Kanun'),
    ('2027-03-08', 'Ramazan Bayramı arifesi', 'religious', 1, 'Diyanet resmî tatil takvimi'),
    ('2027-03-09', 'Ramazan Bayramı 1. gün', 'religious', 0, 'Diyanet resmî tatil takvimi'),
    ('2027-03-10', 'Ramazan Bayramı 2. gün', 'religious', 0, 'Diyanet resmî tatil takvimi'),
    ('2027-03-11', 'Ramazan Bayramı 3. gün', 'religious', 0, 'Diyanet resmî tatil takvimi'),
    ('2027-04-23', 'Ulusal Egemenlik ve Çocuk Bayramı', 'national', 0, '2429 s. Kanun'),
    ('2027-05-01', 'Emek ve Dayanışma Günü', 'national', 0, '2429 s. Kanun'),
    ('2027-05-15', 'Kurban Bayramı arifesi', 'religious', 1, 'Diyanet resmî tatil takvimi'),
    ('2027-05-16', 'Kurban Bayramı 1. gün', 'religious', 0, 'Diyanet resmî tatil takvimi'),
    ('2027-05-17', 'Kurban Bayramı 2. gün', 'religious', 0, 'Diyanet resmî tatil takvimi'),
    ('2027-05-18', 'Kurban Bayramı 3. gün', 'religious', 0, 'Diyanet resmî tatil takvimi'),
    ('2027-05-19', 'Kurban Bayramı 4. gün; Atatürk''ü Anma, Gençlik ve Spor Bayramı', 'religious', 0, 'Diyanet resmî tatil takvimi; 2429 s. Kanun'),
    ('2027-07-15', 'Demokrasi ve Millî Birlik Günü', 'national', 0, '2429 s. Kanun'),
    ('2027-08-30', 'Zafer Bayramı', 'national', 0, '2429 s. Kanun'),
    ('2027-10-28', 'Cumhuriyet Bayramı arifesi', 'national', 1, '2429 s. Kanun'),
    ('2027-10-29', 'Cumhuriyet Bayramı', 'national', 0, '2429 s. Kanun');

INSERT INTO calendar_coverage (year, checked_on, note) VALUES
    (2026, '2026-12-29', 'Diyanet 2026: https://vakithesaplama.diyanet.gov.tr/icerik.php?icerik=158'),
    (2027, '2026-12-29', 'Diyanet 2027: https://vakithesaplama.diyanet.gov.tr/icerik.php?icerik=159');

INSERT INTO warning_text (code, template, valid_from) VALUES
    ('SG-UYR-03',
     'Bu tarih, girdiğiniz tebliğ tarihine ({notification_date}) ve tebliğ şekline ({method}) göre bilgilendirme amacıyla hesaplanmıştır. Usulsüz tebligat veya özel kanun hükümleri sonucu değiştirebilir. İşleminizi son güne bırakmamanız ve bir avukatla teyit etmeniz önerilir. Avukat tutamıyorsanız baronun ücretsiz Adli Yardım Bürosu''na başvurabilirsiniz.',
     '2026-12-09');

-- Contact details from the bar's website (checked 29.12.2026):
-- https://eskisehirbarosu.org.tr/adli-yardim-burosu and https://eskisehirbarosu.org.tr/iletisim
-- Phone and e-mail belong to the bureau. The postal address is the bar's.
INSERT INTO legal_aid_office (office_id, name, city, location, phone, email, address, url, last_checked, note) VALUES
    (1, 'Eskişehir Barosu Adli Yardım Bürosu', 'Eskişehir',
     'Eskişehir Adalet Sarayı, Z-27 no''lu oda',
     '0 222 240 71 72', 'adliyardim@eskisehirbarosu.org.tr',
     'Kurtuluş Mahallesi, Yargı Sokak No:20, Odunpazarı / Eskişehir',
     'https://eskisehirbarosu.org.tr/adli-yardim-burosu', '2026-12-29',
     'Applications by phone or orally are not accepted (bar website).');
