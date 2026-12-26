# Line-end hyphens: the editor's rulings

A word the print breaks at a line end that the corpus cannot account for. `close`
and `keep` rule a hyphen standing at the line end; `join` rules a word broken
with **no hyphen printed at all**, which nothing on the line can tell from two
words, and the row spells it whole, its own hyphen included. The ruling is about
the word, matched without regard to case, and holds wherever the word breaks.
Read by `harness/rulings.py`.

| token | ruling | note |
|---|---|---|
| ђоон-каlе́ | join | 1-370 l27–28 sets «ђоон» / «каlе́» with no hyphen at the break; the page sets ђоон-каlе́ whole four times (the editor, 2026-12-25) |
| э́рмэ-чын | close | 1-401 l6 breaks it at «э́рмэ-» / «чын»; э́рмэчын is the word wherever it is set whole (the editor, 2026-12-25) |
| жертвопри-ношеніяхъ | close | broken by the turn 1-033 / 1-034 (the editor, 2026-12-26) |
| оленевода-волка | keep | broken by the turn 1-039 / 1-040 (the editor, 2026-12-26) |
| пожа-луюсь | close | broken by the turn 1-119 / 1-120 (the editor, 2026-12-26) |
| роз-маха | close | broken by the turn 1-297 / 1-298 (the editor, 2026-12-26) |
| нато-птала | close | broken by the turn 1-337 / 1-338 (the editor, 2026-12-26) |
| недвижно-живущаго | keep | broken by the turn 1-366 / 1-367 (the editor, 2026-12-26) |
| при-будемъ | close | broken by the turn 1-409 / 1-410 (the editor, 2026-12-26) |
| эйге-лина | close | broken by the turn 1-446 / 1-447 (the editor, 2026-12-26) |
| пока-жутся | close | broken by the turn 1-071 / 1-072 (the editor, 2026-12-26) |
| ут-тэкаю | close | broken by the turn 1-121 / 1-122 (the editor, 2026-12-26) |
| бо̀ль-шимъ | close | 1-263 breaks it at a line end (the editor, 2026-12-26) |
| Тенан-тө́мӈы | close | broken on 1-028, 1-220; printed whole on 1-027, 1-028, 1-029, 1-030 and 3 more (the editor, 2026-12-26) |
| Кэ́-ӈычвэў | close | broken on 1-029; printed whole on 1-214, 1-215 (the editor, 2026-12-26) |
| Lаwтыlы-wа́lын | close | broken on 1-044; printed whole on 1-044, 1-047, 1-147, 1-148 and 7 more (the editor, 2026-12-26) |
| Эlэ́н-нут | close | broken on 1-047; printed whole on 1-034, 1-044, 1-390, 1-391 and 5 more (the editor, 2026-12-26) |
| попо́каl-ђын | close | broken on 1-062; printed whole on 1-159, 1-162, 1-177 (the editor, 2026-12-26) |
| ӄӓlэ́l-вын | close | broken on 1-086; printed whole on 1-303 (the editor, 2026-12-26) |
| ђа́јмы-чыlын | close | broken on 1-122; printed whole on 1-122 (the editor, 2026-12-26) |
| Тор-га́нр̌а | close | broken on 1-156; printed whole on 1-157 (the editor, 2026-12-26) |
| Ајӈан-ва́т | close | broken on 1-157; printed whole on 1-192, 1-195, 1-197, 1-357 (the editor, 2026-12-26) |
| кэ́ј-міткін | close | broken on 1-196; printed whole on 1-054, 1-195 (the editor, 2026-12-26) |
| Ме́-тыӈо | close | broken on 1-247, 1-248; printed whole on 1-043, 1-246, 1-247, 1-248 (the editor, 2026-12-26) |
| Мээ́м-ђын | close | broken on 1-257; printed whole on 1-257, 1-258, 1-263 (the editor, 2026-12-26) |
| Ӈарђы-ноlо́т | close | broken on 1-264; printed whole on 1-264 (the editor, 2026-12-26) |
| Ку́-ніӈӓ | close | broken on 1-270; printed whole on 1-268, 1-269, 1-270 (the editor, 2026-12-26) |
| Пэр-ру́пэр | close | broken on 1-275; printed whole on 1-273, 1-275 (the editor, 2026-12-26) |
| Му-łу́wђі | close | broken on 1-284, 1-285, 1-286, 1-286; printed whole on 1-030, 1-034, 1-283, 1-284 and 3 more (the editor, 2026-12-26) |
| Атты-ђы́ткы | close | broken on 1-291; printed whole on 1-033, 1-034, 1-291, 1-292 and 1 more (the editor, 2026-12-26) |
| Ну́тэ-нутъ | close | broken on 1-292; printed whole on 1-291, 1-292, 1-293 (the editor, 2026-12-26) |
| А́й-ђынто | close | broken on 1-321, 1-322, 1-322; printed whole on 1-316, 1-317, 1-319, 1-320 and 2 more (the editor, 2026-12-26) |
| Ку́р-кыль | close | broken on 1-332; printed whole on 1-332, 1-339, 1-340 (the editor, 2026-12-26) |
| ына́-тыlђын | close | broken on 1-348, 1-373; printed whole on 1-130, 1-348 (the editor, 2026-12-26) |
| ты-кы́ђаӄ | close | broken on 1-350; printed whole on 1-042, 1-350, 1-351, 1-352 (the editor, 2026-12-26) |
| Пічву́-чін | close | broken on 1-369; printed whole on 1-369 (the editor, 2026-12-26) |
| Јӓ-ку́ннін | close | broken on 1-387; printed whole on 1-047, 1-147, 1-148, 1-149 and 5 more (the editor, 2026-12-26) |
| Нанкач-ђа́т | close | broken on 1-388; printed whole on 1-387 (the editor, 2026-12-26) |
| Ӈа́рђы-нен | close | broken on 1-435; printed whole on 1-028, 1-032, 1-034, 1-054 and 11 more (the editor, 2026-12-26) |
| ме́ркич-кин | close | broken on 1-448; printed whole on 1-448 (the editor, 2026-12-26) |
| Яры-на́утъ | close | broken on 1-457; printed whole on 1-455, 1-456, 1-457 (the editor, 2026-12-26) |
| Рана́ур-гинъ | close | broken on 1-468, 1-469, 1-469; printed whole on 1-468, 1-469 (the editor, 2026-12-26) |
| Квет-чо́унъ | close | broken on 1-472; printed whole on 1-472, 1-473 (the editor, 2026-12-26) |
| пі-пы́кыlђын | close | broken on 1-211; the same stem is closed in the compound beside it, 1-211 (the editor, 2026-12-26) |
| Lы́е-пче́каl-ђын | close | broken on 1-216; пче́каlђын is closed on the same page; the first hyphen stays (the editor, 2026-12-26) |
| Эну́р-мынъ | close | broken on 1-281; Энурмынъ, without the stress, on 1-281 (the editor, 2026-12-26) |
| ва̂ђ-пче-ка́lђын | close | broken on 1-304; its second half is пче́каlђын, whole on 1-216, with the stress one syllable earlier; the first hyphen stays (the editor, 2026-12-26) |
| Пічву́-чінъ | close | broken on 1-369; the same name is Пічву́чін on 1-369 (the editor, 2026-12-26) |
| Lо́l-ђы́lын | close | broken on 1-427; Lо́lђыlын, with one stress, on 1-051, 1-232, 1-425 (the editor, 2026-12-26) |
| Кирі-а́нво-о-о | close | broken on 1-456; the name is Киріа́нво on 1-457; the drawn-out hyphens stay (the editor, 2026-12-26) |
| Ра́ўчһа-женщина | keep | broken on 1-188; printed so inside a line on 1-188 (the editor, 2026-12-26) |
| Э-ђэ-ђэ-ђэ-ђэ́й | keep | broken on 1-369; the same cry, Э-ђэ-ђэ-ђэй, on the same page (the editor, 2026-12-26) |
| Кыі-тэ́ђын | close | broken on 1-024; Кыітэ́ђына, 1-067 (the editor, 2026-12-26) |
| мэwэ́т-чын | close | broken on 1-038; мэwэ́тчы, 1-040 (the editor, 2026-12-26) |
| аӈа̀ӈ-еlөт-кө́ырђын | close | broken on 1-073; єlөткө́ырђын, in the same sentence; the first hyphen stays (the editor, 2026-12-26) |
| а̂lа̂ра̂нто́-урђын | close | broken on 1-074; Ранто́урђын, 1-084; the ending -урђын is never set off elsewhere (the editor, 2026-12-26) |
| пу́у-рыткуркын | close | broken on 1-085; weaker: ы̆ры́ткуркын, 1-083, is whole with the same ending (the editor, 2026-12-26) |
| wа́-ырђын | close | broken on 1-086; -ва́ырђын, whole in every compound (Аӈа̀ӈ-ва́ырђын, 1-028) (the editor, 2026-12-26) |
| вы́-јоlын | close | broken on 1-086; wы́јоlын, on the same page (the editor, 2026-12-26) |
| еначһеӄа́анмы-кє̆lен | close | broken on 1-089; the ending is closed in тыlв-а́керкє̆lен, 1-067, and Атѵмӈеwет̀һа́wкє̆lен, 1-290 (the editor, 2026-12-26) |
| ы́нпы-ӄаа́ј-ӈын | close | broken on 1-090; the ending is closed after ј everywhere (Кэ́јӈын, 1-040; тен-ко́јӈын, 1-091); the first hyphen stays (the editor, 2026-12-26) |
| кэ-lэ́тӓ | close | broken on 1-098; Рі́lэ-кэlэ́тӓ, 1-318 (the editor, 2026-12-26) |
| рырвенр̌ыјо́-чѵм-ӈа̀чһын | close | broken on 1-113; чѵмӈа̀- is one piece in чѵмӈа̀-ке́lвај, 1-147; the first hyphen stays (the editor, 2026-12-26) |
| Кэ́у-мынъ | close | broken on 1-276; Кэ́ўмын, on the same page (the editor, 2026-12-26) |
| мыђмы́ђ-lыӈын | close | broken on 1-364; мыјмы́ђlыӈын, 1-063 (the editor, 2026-12-26) |
| Јыр-кытоwа́łа̂н | close | broken on 1-421; Јыркытоwа́ðа̂н, 1-044 (the editor, 2026-12-26) |
| Vega-Expeditionens | keep | broken on 1-062; a title of two capitalised words (the editor, 2026-12-26) |
| Сиби-ряковымъ | close | a surname, broken on 1-015 and 1-021 (the editor, 2026-12-26) |
| Зале-мана | close | Залеманъ, 1-023 (the editor, 2026-12-26) |
| полубасно-словные | close | полубаснословныя, 1-050 (the editor, 2026-12-26) |
| новопріобрѣ-теннымъ | close | one word, broken inside its second part on 1-032 (the editor, 2026-12-26) |
| двумуже-ства | close | one word, broken on 1-034 (the editor, 2026-12-26) |
| тюлен-чиками | close | тюленчикъ, 11 times (the editor, 2026-12-26) |
| похищаю-щаго | close | похищающимъ is printed whole; broken on 1-042 (the editor, 2026-12-26) |
| право-подобны | close | женоподобный, мужеподобной; broken on 1-050 (the editor, 2026-12-26) |
| чуван-скіе | close | чуванскихъ; broken on 1-061 (the editor, 2026-12-26) |
| услы-шанія | close | one word, broken on 1-070 (the editor, 2026-12-26) |
| по-грузившагося | close | one word, broken on 1-070 (the editor, 2026-12-26) |
| разроз-няется | close | разрознится, разрознились; broken on 1-071 (the editor, 2026-12-26) |
| От-кликающая | close | one word, broken on 1-071 (the editor, 2026-12-26) |
| Крово-помазаніе | close | кровопомазаніе, twice (the editor, 2026-12-26) |
| при-лагат | close | an abbreviation of прилагательное, broken on 1-090 (the editor, 2026-12-26) |
| за-чаунскихъ | close | one word, broken on 1-091 (the editor, 2026-12-26) |
| Эй-невія | close | Эйневіи, 1-118 (the editor, 2026-12-26) |
| Ранавкур-гынъ | close | Ranaˊwkurg̣ɪn, The Chukchee, 2-245; Утильгынъ, Эыльгынъ (the editor, 2026-12-26) |
| Пенель-кутовъ | close | Пенелькутовъ, twice (the editor, 2026-12-26) |
| Героль-гыномъ | close | names join -гынъ: Утильгынъ, Эыльгынъ, Ваалиргынъ (the editor, 2026-12-26) |
| сель-дятки | close | сельдятка; broken on 1-122 (the editor, 2026-12-26) |
| двѣнадцати-перстую | close | two other breaks fall inside the word, двѣнад-цатиперстную, 1-142, 1-147 (the editor, 2026-12-26) |
| двѣнад-цатиперстную | close | one word, broken on 1-142 and 1-147 (the editor, 2026-12-26) |
| китово-усовой | close | китовоусовымъ; broken on 1-168 (the editor, 2026-12-26) |
| китово-усовый | close | китовоусовымъ; broken on 1-226 (the editor, 2026-12-26) |
| гру-диться | close | one word, broken on 1-182 (the editor, 2026-12-26) |
| обез-силѣетъ | close | обезсилѣвъ, обезсилѣлъ; broken on 1-198 (the editor, 2026-12-26) |
| НИ-КОЛАЕВИЧУ | close | a patronymic, broken on 1-203 (the editor, 2026-12-26) |
| чернолысо-вые | close | чернолысовый, twice (the editor, 2026-12-26) |
| ша-маненья | close | шаманенье; broken on 1-242 (the editor, 2026-12-26) |
| склочи-лась | close | one word, broken on 1-253 (the editor, 2026-12-26) |
| обезсили-ваются | close | обезсиливаюсь, обезсиливается; broken on 1-272 (the editor, 2026-12-26) |
| Инэ-тлинецъ | close | Инэтлинскаго; broken on 1-275 (the editor, 2026-12-26) |
| Нэтэкэнгыч-вынъ | close | Нэтэкэнгычвынъ is printed whole; broken on 1-280 (the editor, 2026-12-26) |
| Нэтэкэнгыч-вына | close | Нэтэкэнгычвынъ is printed whole; broken on 1-280 (the editor, 2026-12-26) |
| Свис-нулъ | close | one word, broken on 1-287 (the editor, 2026-12-26) |
| жено-отнятый | close | жено- is always joined: женоподобный, женоотнимателей (the editor, 2026-12-26) |
| пусто-словная | close | пустословный; broken on 1-332 (the editor, 2026-12-26) |
| пусто-словный | close | пустословный; broken on 1-339 (the editor, 2026-12-26) |
| по-уменьшу | close | one word, broken on 1-334 (the editor, 2026-12-26) |
| камеш-нику | close | one word, broken on 1-335 (the editor, 2026-12-26) |
| шу-ревья | close | шуревья, шуревьямъ; broken on 1-338 (the editor, 2026-12-26) |
| кишеч-ками | close | one word, broken on 1-338 (the editor, 2026-12-26) |
| вариль-щицы | close | one word, like топильщица; broken on 1-343 (the editor, 2026-12-26) |
| Россо-махѣ | close | россомаха; broken on 1-343 (the editor, 2026-12-26) |
| корене-саламат-чику | close | the break is inside саламатчику, 1-363; the first hyphen is the word's (the editor, 2026-12-26) |
| много-оленному | close | многооленный; broken on 1-370 (the editor, 2026-12-26) |
| Жено-отниматели | close | женоотнимателей, twice (the editor, 2026-12-26) |
| при-незъ | close | one word, a misprint of принесъ (errata.md); broken on 1-382 (the editor, 2026-12-26) |
| чи-килѣ | close | чикиль, twice (the editor, 2026-12-26) |
| катя-щагося | close | one word, broken on 1-401 (the editor, 2026-12-26) |
| полу-стоячемъ | close | полу- is never hyphenated (the editor, 2026-12-26) |
| раз-бивательницы | close | one word, broken on 1-413 (the editor, 2026-12-26) |
| Неви-дѣнные | close | one word, broken on 1-416 (the editor, 2026-12-26) |
| добро-умныя | close | доброумными; broken on 1-437 (the editor, 2026-12-26) |
| нар-тишку | close | one word, broken on 1-451 (the editor, 2026-12-26) |
| дрово-возка | close | дрововозки; broken on 1-451 (the editor, 2026-12-26) |
| кавра-линамъ | close | кавралины; broken on 1-466 (the editor, 2026-12-26) |
| Ко-тэна | close | Ко́тэнъ, 1-472 (the editor, 2026-12-26) |
| Восточно-Сибирскимъ | keep | восточно-сибирскій (the editor, 2026-12-26) |
| Историко-Филологическому | keep | историко-филологическое (the editor, 2026-12-26) |
| русско-юкагирскомъ | keep | русско-юкагирскими (the editor, 2026-12-26) |
| духо-вдохновенные | keep | духо-вдохновленныхъ, 1-073 (the editor, 2026-12-26) |
| Преподаваемо-небыло | keep | a document of 1791, set letter for letter, 1-049 (the editor, 2026-12-26) |
| люди-половинки | keep | люди-невидимки (the editor, 2026-12-26) |
| Маньо-дружокъ | keep | Куркыль-дружокъ (the editor, 2026-12-26) |
| Что-же | keep | что-же, 58 times (the editor, 2026-12-26) |
| колымско-русское | keep | чукотско-русскій, русско-колымское (the editor, 2026-12-26) |
| Аре-нуквать | keep | names set Аре- with a hyphen: А̂ра̀-вере́тірђын, 1-108; Arê-qaˊño, The Chukchee, 1-101 (the editor, 2026-12-26) |
| европейско-американскими | keep | сѣверно-американскаго (the editor, 2026-12-26) |
| желѣзно-пластинчатыхъ | keep | желѣзно-когтистыми (the editor, 2026-12-26) |
| солнечно-владычной | keep | the same, on the same page, 1-204 (the editor, 2026-12-26) |
| сѣро-пятнистое | keep | пестро-пятнистаго, сиво-пятнистое (the editor, 2026-12-26) |
| кому-нибудь | keep | что-нибудь, кто-нибудь (the editor, 2026-12-26) |
| ново-сшитое | keep | ново-надѣтой; only set words are joined, новорожденный (the editor, 2026-12-26) |
| желѣзно-рогій | keep | желѣзно-когтистыми, худо-рогаго (the editor, 2026-12-26) |
| гости-старики | keep | two nouns, like ребенка-борца; broken on 1-302 (the editor, 2026-12-26) |
| пастушекъ-мальчикъ | keep | two nouns, like ребенка-борца; broken on 1-319 (the editor, 2026-12-26) |
| пестро-сивые | keep | пестро-сивая, пестро-сивыхъ (the editor, 2026-12-26) |
| все-таки | keep | 35 times against всетаки 5 (the editor, 2026-12-26) |
| пестро-гнѣдое | keep | пестро-сивая, пестро-пѣгій (the editor, 2026-12-26) |
| Худо-силенъ | keep | the book sets both, худо-звучащій and худогнѣвный; a tie keeps the print (the editor, 2026-12-26) |
| пестро-желѣзнымъ | keep | пестро-сивая, пестро-пѣгій (the editor, 2026-12-26) |
| хозяйка-дѣвушка | keep | сирота-дѣвушка (the editor, 2026-12-26) |
| ребенка-мальчика | keep | ребенка-борца (the editor, 2026-12-26) |
| велико-уменъ | keep | the book sets both, много-умная and доброумными; a tie keeps the print (the editor, 2026-12-26) |
| вѣчно-движущуюся | keep | божественно-вдохновенная; broken on 1-435 (the editor, 2026-12-26) |
| раз-разстелите | keep | the prefix printed twice, 1-335; corrected in errata.md (the editor, 2026-12-26) |
| ВБЛИ-ЧЕСТВА | close | broken on 1-048, a misprint for ВЕЛИЧЕСТВА; corrected in errata.md (the editor, 2026-12-26) |
