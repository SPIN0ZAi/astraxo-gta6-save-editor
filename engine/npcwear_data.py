# Data only: no imports, no file access. Written by tools/gen_npcwear_data.py: do not change it by hand.
# Contains material from VIce Studio by Loomirr, GPL-3.0 (https://github.com/Loomirr/VIceStudio), an unofficial modified
# version of Save Garage: its assets/cast-layers.json (the 17 drawing records, made by VIce from the game's Xbox 1.0.2.1
# files) and assets/cast-wardrobe.json (slots, some names, Dook's outfits). Based on Save Garage by NotHGM
# (https://github.com/NotHGM/save-garage): its engine/npcpiecedata.py (1.63.1), the model and the wearers of each piece.
# Both GPL-3.0; see NOTICE.md and NOTICE-SaveGarage. The names in NAME are Astra XO's own.
"""The data of engine/npcwear.py ("Clothes of characters", Trial). RECORDS_Z: the 17 records, each the exact text of its
line in VIce's cast-layers.json, joined by a newline, zlib-compressed and base64 (records() in npcwear.py unpacks it).
RECORD_SHA: sha256 of each record's text, by kit. SOURCE_SHA: sha256 of cast-layers.json. PIECES: one dict per piece:
kit, name, model, body ('jason'), slot (the wardrobe slot, hex), states (hex, the order of the record), wearers (who wears
it in the game, Save Garage's list), vice (VIce's name of it). OUTFITS: Dook's outfits, [kit, state] each."""
SOURCE = {'vice': 'VIce Studio by Loomirr, GPL-3.0, assets/cast-layers.json and cast-wardrobe.json (2026-12-16)',
          'sg': 'Save Garage 1.63.1 by NotHGM, GPL-3.0, engine/npcpiecedata.py'}
SOURCE_SHA = 'c31f7b392641576c0e8d10ef9985761915de7ad44831bd298461180677b833ac'
ORDER = ('c3eec7e4', '4928ba55', '5cab126b', 'fb742b85', 'ac629c44', '41e002f4', '6c1832c8', '6d82a4a8', '2413b688', '1193fb76', 'f612293f', '6e642a0a', '74147033', 'c12ba7d3', 'fe65abc4', '8d05cdc0', '958612ae')
RECORD_SHA = {
    'c3eec7e4': '26f094552acaf150acf4ec8c2ac3ec3401e0e45652e89decc6486dc274c39845',
    '4928ba55': '80368987c87f2c8722cbcd31253de4a77d82bb9176c8e725456939516933cc61',
    '5cab126b': 'bce9ef0bdcebe31f80652651ec8a4773757b00d6b2a2d05cee8d17063fa5cfa9',
    'fb742b85': '831f42ed36500e9556f7d04a6c73c9506edba92cee5f07bca473f0af28af7818',
    'ac629c44': '2668900836d98fa170f009269e575b266f237d22a75aedae915f0b348c4de727',
    '41e002f4': '1adad460d16dcefe21612d24eef0106ab6629a5c02052ccff8e353b2a417356a',
    '6c1832c8': '5709ce2c25edbf2a5bc40ce1169f947dc918a605c0e143f628a71e0fc4bcde98',
    '6d82a4a8': 'db838342b594f6455920b906b28eda118665f00b2aff5e2d95d7e11dee15428e',
    '2413b688': '9ac6aab23ba52bccb1567ab9491836454b561ef5e2f4ec8f9be46f22e21a6f0e',
    '1193fb76': 'a0b8d4e84c09537312f46f573d41a1001cf2cd118be17ec7ad772330a14ce27d',
    'f612293f': '8f39d8595733c0abb018808db0c5287c01693e8f5c2711fb34a85c50e2ca02e1',
    '6e642a0a': 'dedac115c58c5d1e21e71eb82643479f0ddb96c92d66207f12243e47c52e9ac0',
    '74147033': '37e180f23065adaa04e735b17bc97a1e84b119c6d4598184d48b9624b1f21522',
    'c12ba7d3': '6adfab00dd1794dfa3e50019b254ffcf4f37723d12b9faae2c2dd42c3fbbbc23',
    'fe65abc4': '2d2b2f481198b3024c5bf0badad2bda64d1540c6e31c493bdceb9b1853c9c181',
    '8d05cdc0': '754edc7594cfa7d56c80032b8dff685e685de49f8102bea47dc93d0f10ecb28d',
    '958612ae': 'b2042edea2a922230a85de631006601250b9c364d15f6f553e25d2a6a85dca7d',
}
RECORDS_Z = (
    'eNrtXcmO8ziSvvdjFOZYBwbXYN8q80+/RKMx4AoMBugBGn2YQaHffUJ2phfZpmVbkmU7CoVCWUnaFBn84ouN/PO3/xD/aw1IcNr/'
    '9tc/f/uPHP4Vfvvrb+J/kyoluaJ/+/fvXSOBgj6rXiPx/c93oxJDqoDpt7/+7c/usyoh55TdYSeti4Tkfzppm6XNXh1+4eb7XIq+'
    'QFz3p5ZAX48l9sZgs8vSCSlMVMLFn7GE7JSq6bCxLNZ566RUiL76/N04W/QRXD1sXHKpNaoYgwo2Jffd2GegEWbsNXYApsSqTYYC'
    'oL4bRyeClAloSv6+eQLZyJg8HHa3OupMI/vuhsp6XE/K3w5aFS1SqpZa7T8O1FJ6F3qPNXRjyqX32CpVolKu99hZRa/la+9xDZEm'
    'IZneY1pBp0CSePx9PWBlagXfLXU34PQ///hX+ce/qOV//eNf/xn++c/wf92K/nf5v3VnRWN1Sdbu2eYb/7Ze+y8hQH3R0wNBGPPD'
    '39dvcWF466aqyv7wJhlR98EbVEqr1bDh1e9/Doe36v75Wq3WX7j6WH/8/rBauf0Pu790r7la/Vodj+hD//K/tLt59r638Iiz97GC'
    'Fa7M3ljVSj50eL+k+sQVQeKpZmr1tdcHUNgZhvclrJQfqI9X+vjDkajcIXvn5ehLAomS+1ko27Wceue2Z2/1IeELhLppjs5vpzuG'
    't/pChV9iGO6tPjcf1OrgL+7r5wMe94GBw3skLH9rkeisANJYpC3XD4iAqOiD3z4AWdHItWLcvNM5liFS8EbJwCzjXVmGdAZpUvQJ'
    'MLCTqPFrsap0+6rMxjKs8erXp/QPVeOnec/1ULrWQuWIBE3De7YfcH6WMYD3zEyCmrxnrS0Oec/PBzvZ8O7iPQeiMnR4qtZcmWXc'
    'wjIeCcujswydHNK8lpFYRogetAkCM+oMqJosI0uJSEwAQ8LkimyyDFBRBUNfb0NyVYkmy8CcvMgahZHalOyZZbAvg30Z483eAM/B'
    '4OHZUYZ3rQYdurjuzOJeXrW7PAeTLO54On0slrFRpZ96N1a5UD2ZQ60aEVhPsjV+JM7yLa1x3eklWvzFWONb/8CBpfnI4Z32D9zg'
    'LIhnWMYU/oGZWca1/oHph3dtXOT3QyYzwfDG8w+MZY2PFxe5c3FrlFA2pOYcR7trjs5vp3Fl70aPxdHskTn3h/uUq+U7ScePmKhQ'
    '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'
    'MA=='
)
PIECES = (
    {'kit': 'c3eec7e4', 'name': 'Jeans, cross patches', 'model': 'pantsjeans_mr1_006', 'body': 'jason', 'slot': '7b3af719', 'states': ['44e21c90', '0ca9532a', '4c78838e', 'daff4881', '03afcf04', '14170357', '90351576', 'de1a40c3', 'd0e21464', '8efba6eb', '89d84801', 'c1b3a374', '564e82cf', '4818e9c8', '3b218482', '8ee68480', 'bfdd31ce', '0ec314c7', '13cb4c5a', '0d63ac6a', 'f75298dc'], 'wearers': ['DWNPLY', 'Dook'], 'vice': 'Dook’s blue loose-fit jeans · Black cross patches'},
    {'kit': '4928ba55', 'name': 'Jeans, dark blue', 'model': 'pantsjeans_mr1_006', 'body': 'jason', 'slot': '7b3af719', 'states': ['44e21c90', '0ca9532a', '4c78838e', 'daff4881', '03afcf04', '14170357', '90351576', 'de1a40c3', 'd0e21464', '8efba6eb', '89d84801', 'c1b3a374', '564e82cf', '4818e9c8', '3b218482', '8ee68480', 'bfdd31ce', '0ec314c7', '13cb4c5a', '0d63ac6a', 'f75298dc'], 'wearers': ['Dook'], 'vice': 'Dook’s dark-blue loose-fit jeans'},
    {'kit': '5cab126b', 'name': 'Jeans, distressed', 'model': 'pantsjeans_mr1_016', 'body': 'jason', 'slot': '7b3af719', 'states': ['44e21c90', '0ca9532a', '4c78838e', 'daff4881', '03afcf04', '14170357', '90351576', 'de1a40c3', 'd0e21464', '8efba6eb', '89d84801', 'c1b3a374', '564e82cf', '4818e9c8', '3b218482', '8ee68480', 'bfdd31ce', '0ec314c7', '13cb4c5a', '0d63ac6a', 'f75298dc'], 'wearers': ['Dook'], 'vice': 'Dook’s blue distressed jeans'},
    {'kit': 'fb742b85', 'name': 'Navy compression tank', 'model': 'tanktopcasual_mr1_030', 'body': 'jason', 'slot': '025dd593', 'states': ['44e21c90'], 'wearers': ['Dook', 'Watersports Tourist Glam Swim (M)'], 'vice': 'Navy compression tank'},
    {'kit': 'ac629c44', 'name': 'Tank top, style 0', 'model': 'tanktopcasual_mr1_000', 'body': 'jason', 'slot': '025dd593', 'states': ['44e21c90', '5c65b9f9'], 'wearers': ['Boobie', 'Cal', 'Danny', 'Dealergoon Joe', 'Dook', "Dre'Quan", 'Mario the Dancer'], 'vice': 'Tanktopcasual · AC629C44'},
    {'kit': '41e002f4', 'name': 'Tank top, style 8', 'model': 'tanktopcasual_mr1_008', 'body': 'jason', 'slot': '025dd593', 'states': ['44e21c90'], 'wearers': ['Andrés', 'Dook'], 'vice': 'Tanktopcasual · 41E002F4'},
    {'kit': '6c1832c8', 'name': 'Denim jacket', 'model': 'jacketdenim_mr1_000', 'body': 'jason', 'slot': '022bd537', 'states': ['44e21c90', '668eb5c3', '788c69c1'], 'wearers': ['Dook'], 'vice': 'Jacketdenim · 6C1832C8'},
    {'kit': '6d82a4a8', 'name': 'White low-top sneakers', 'model': 'shoessneakers_mr1_017', 'body': 'jason', 'slot': '85fc2386', 'states': ['44e21c90', '209251c0', '1e2f0834', '6fa34840', '79235e4a', 'c90f7944', 'b8ccc339', '808aafb5', '3d26f8c9', '50b5fafe', 'e2739e7b', 'c895831d', 'b93ce448'], 'wearers': ['Dook'], 'vice': 'White low-top sneakers'},
    {'kit': '2413b688', 'name': 'Sneakers', 'model': 'shoessneakers_mr1_000', 'body': 'jason', 'slot': '85fc2386', 'states': ['44e21c90', '209251c0', '1e2f0834', '6fa34840', '79235e4a', 'c90f7944', 'b8ccc339', '808aafb5', '3d26f8c9', '50b5fafe', 'c895831d', 'e2739e7b', 'b93ce448'], 'wearers': ['Boobie', 'Bridge Operator (M)', 'Dook', 'Hector Bookie', 'PTT Youngin$ (M) #2, Box braids', 'Santino', 'Tourist Beach Pop Sexy (M)', 'Tourist Euro Nightlife (M, young)'], 'vice': 'Shoessneakers · 2413B688'},
    {'kit': '1193fb76', 'name': 'Logger boots', 'model': 'bootslogger_mr1_000', 'body': 'jason', 'slot': '85fc2386', 'states': ['44e21c90', '1e2f0834', '6fa34840', 'c90f7944', 'b8ccc339', '3d26f8c9', 'be6984ff'], 'wearers': ['Airfield Operator (M)', 'Bud', 'Cmp Cmush - guard (M)', 'DJ TipDollaz', 'Dook', 'Factory Worker (M)', 'Party Redneck (M)', 'Pete Galecki', 'Shopkeeper Sea Food Vendor (M)'], 'vice': 'Bootslogger · 1193FB76'},
    {'kit': 'f612293f', 'name': 'Chain necklace', 'model': 'necklacechain_mr1_007', 'body': 'jason', 'slot': 'a94cdcc3', 'states': ['44e21c90', '8dfe0644', 'f9c6ddd4', 'aa42bd7d', 'f0c8a3de', '9d17ba42', '0380f148', '695ddcbe', '413a058c', '72ce83bb', '9f7141fd', 'd29eeca7', 'bca57c65', '8b531701', '9dbbfb97', '5ca08db2', 'af819f22', 'b39992d6', 'c259c4d2', '29e92b58', 'd42fe87e', '220b4517', 'e6df8ddd', 'd216dfae'], 'wearers': ['Bush', 'Dook'], 'vice': 'Necklacechain · F612293F'},
    {'kit': '6e642a0a', 'name': 'Iced rings', 'model': 'ringsice_mr1_000', 'body': 'jason', 'slot': '259c49af', 'states': ['44e21c90'], 'wearers': ['Artim', 'Cryptonut', 'Dook', "Dre'Quan", 'Herbert Watson', 'New Ager (M)', 'Percy', 'Photographer (M)', 'President Russo', 'Randy Kozlov', 'Raymond', 'Rob Car Salesman', 'San4San (M), 2 strands', 'San4San (M), Straight quiff', 'Yasmani Cabrera'], 'vice': 'Bodypiercingsmulti · 6E642A0A'},
    {'kit': '74147033', 'name': 'Stud earrings', 'model': 'piercingsstud_mr1_001', 'body': 'jason', 'slot': '5f8d7725', 'states': ['44e21c90', '6fa34840', 'b8ccc339'], 'wearers': ['Boobie Driver', 'Cass', 'DJ TipDollaz', 'DWNPLY', 'Dook', 'Frankie Delight', 'Genpop Cuban Casual (M)', 'Kamal', 'Local Swim (M)', 'Maleek Rivers', 'Mario the Dancer', 'Pooch', 'S4S Artist 01', 'San4San - boss (M), medium wicks', 'San4San - guard (M)', 'Tourist Glam Casual Heavy (M, young)', 'Vypertec', 'Watersports Tourist Glam Swim (M)'], 'vice': 'Bodypiercingsmulti · 74147033'},
    {'kit': 'c12ba7d3', 'name': 'Crowex watch', 'model': 'watchcrowex_mr1_000', 'body': 'jason', 'slot': '01add2ee', 'states': ['44e21c90', 'b8ccc339'], 'wearers': ['Bar Dancer', 'Big Mike', 'Bush', 'Dook', 'Dylan Mac', 'Genpop Cuban Casual (M)', 'Giorgio Gallo', 'Hector Bookie', 'Hotel Squatter', 'Local Swim (M)', 'Maleek Rivers', 'Royce', 'S4S Artist 02', 'Vice City Phony Swim (M)'], 'vice': 'Watchcrowex · C12BA7D3'},
    {'kit': 'fe65abc4', 'name': 'Gold chain bracelet', 'model': 'braceletchain_mr1_007', 'body': 'jason', 'slot': '0c065c44', 'states': ['44e21c90'], 'wearers': ['Andrés', 'Boobie', 'Cmp Ectsy (M)', 'Dook', 'Fro Cigar (M)', 'Kamal', 'Maleek Rivers', 'San4San - boss (M)', 'San4San - boss (M), Curly afro', 'San4San - guard (M), Curly afro 2', 'Tal DJ Bd', 'Tyrone Russo'], 'vice': 'Gold chain bracelet'},
    {'kit': '8d05cdc0', 'name': 'Square sunglasses', 'model': 'shadessquare_mr1_013', 'body': 'jason', 'slot': '671df70d', 'states': ['44e21c90', 'ebfd59b5', '7f1615e5'], 'wearers': ['Cellerica Security (M) #2', 'Dook', 'Private Security Highend (M)', 'Raver Nightlife (M, young)', 'Shopkeeper Car Sale Slow (M)', 'Tourist Hipster Swim (M, young)'], 'vice': 'Shadessquare · 8D05CDC0'},
    {'kit': '958612ae', 'name': 'Chain with 1800 pendant', 'model': 'necklacependant_mr1_069', 'body': 'jason', 'slot': 'a94cdcc3', 'states': ['44e21c90'], 'wearers': ['Kodak'], 'vice': 'Kodak’s chain'},
)
OUTFITS = (
    {'id': 'dook', 'name': "Dook's outfit", 'who': 'Dook', 'pieces': [['6d82a4a8', '1e2f0834'], ['6e642a0a', '44e21c90'], ['74147033', '44e21c90'], ['c3eec7e4', '44e21c90'], ['fb742b85', '44e21c90'], ['f612293f', '44e21c90'], ['fe65abc4', '44e21c90'], ['c12ba7d3', '44e21c90'], ['8d05cdc0', '44e21c90']]},
    {'id': 'dook_party', 'name': "Dook's party outfit", 'who': 'Dook', 'pieces': [['2413b688', '1e2f0834'], ['6e642a0a', '44e21c90'], ['74147033', '44e21c90'], ['4928ba55', '44e21c90'], ['f612293f', '44e21c90'], ['ac629c44', '5c65b9f9'], ['6c1832c8', '44e21c90']]},
    {'id': 'dook_boots', 'name': "Dook's outfit with boots", 'who': 'Dook', 'pieces': [['6e642a0a', '44e21c90'], ['74147033', '44e21c90'], ['5cab126b', '44e21c90'], ['41e002f4', '44e21c90'], ['f612293f', '44e21c90'], ['fe65abc4', '44e21c90'], ['c12ba7d3', '44e21c90'], ['8d05cdc0', '44e21c90'], ['1193fb76', '44e21c90']]},
)
