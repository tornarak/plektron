# Languages: one ruling per form

Which language each Tier-1 form is in, wherever it stands. `lang` is a code from
`harness/langs.py`; several, space-separated, for a word of each (the page says
`mul`); `und` where the book names no language for it; or `none` for a form that
is not foreign at all. `status` is
`proposed` until a human ratifies it; the TEI carries `#llm` for a proposal and
`#gt` once ratified. `word` is blank, or names the row this spelling is a
variant of, whose own `word` is blank: the word is that row, and its gloss is
every spelling's. `gloss` is the gloss the page prints for the form, in the
book's own words; `gloss-note` says what the form is in the row-writer's, from
what the page says round it. Any of the three may be blank, and all stand at
`#llm` whatever `status` says. `note` quotes what decided the language, and
keeps any context left over. Read by `harness/rulings.py`; gated by
`lexicon check`.

| form | lang | status | word | gloss | gloss-note | note |
|---|---|---|---|---|---|---|
| čauˊču | ckt kpy | ratified |  | rich in reindeer |  | "The name of the Chukchee is derived from the Chukchee word čauˊču"; as Čauˊču: the Reindeer Koryak call themselves so too; a name that is a word takes the word's language (the editor, 2026-12-23) |
| taˊn˙ñɪtan | ckt kpy | proposed |  | Reindeer Koryak | what the Reindeer Chukchee and the Reindeer Koryak call each other; the singular | "both tribes call each other taˊn˙ñɪtan" (Chukchee and Reindeer Koryak) |
| añqaˊlɪt | ckt | proposed |  | sea people |  | "The Maritime Chukchee call themselves ... añqaˊlɪt" |
| aˊñqᴀ | ckt | proposed |  | the sea |  | from the Maritime Chukchee self-name passage; p. 2-218 divination, Chukchee usage |
| ramaˊg̣lat | ckt | proposed |  | seacoast dwellers |  | "Maritime Chukchee call themselves ... ramaˊg̣lat" |
| lɪˊi-yiˊlɪlɪt | ckt | proposed |  | those of genuine language |  | "both Reindeer and Maritime Chukchee call themselves lɪˊi-yiˊlɪlɪt" |
| oraˊwêʟ̣at | ckt | proposed |  | men |  | Chukchee self-name; 2-083 charm-strings among Reindeer Chukchee |
| Yuˊɪt | ypk | proposed |  | man |  | "the Asiatic Eskimo call themselves Yuˊɪt"; (plural of yuk) |
| Yu-piˊɪt | ypk | proposed |  | genuine man |  | "Asiatic Eskimo call themselves Yuˊɪt or Yu-piˊɪt" |
| aˊlva-yêˊlɪlɪt | ckt | proposed |  | those of alien language |  | "called by the Chukchee aˊlva-yêˊlɪlɪt" |
| Čauˊču | ckt kpy | proposed | čauˊču |  |  | "Reindeer Chukchee and the Reindeer Koryak call themselves in a similar way Čauˊču" (3-057); 1-031 maritime people of Chukchee or Koryak shores call themselves Čauˊču |
| êlh-aˊñqa-ñaw-yɪtooˊot | ckt | proposed |  | offspring of the white-sea-woman |  | "which the Chukchee apply to themselves in their heroic tales" |
| umkᴀˊ-neˊlhɪn | ckt | proposed |  | polar-bear skin |  | Chukchee name of the inner room of the winter house |
| ñalaˊwg̣očhɪn | ckt | proposed |  | whalebone receptacle |  | "tool-bag of the Reindeer Chukchee is called" |
| Imlɪˊrɪlɪn | ckt | proposed |  | [month] of the waters |  | "the fifth month of the Chukchee year ... is called" |
| Keliˊlhu | ckt | proposed |  |  | a man-eating beast of a Chukchee legend of the Anui Mountains | name of the book's own world |
| Keˊli-lūˊᵋ | und | proposed |  | spotted face |  | "probably a mispronunciation of Keˊli-lūˊᵋ"; language of the source word not named |
| Čaˊan | ckt | proposed |  | Chaun | a river whose banks were the principal territory of the people the Chukchee tradition calls Čaˊačên | "The Chukchee tradition calls this people ... Čaˊačên, from the Čaˊan or Čaˊwan River" |
| Čaˊwan | ckt | proposed | Čaˊan |  |  | "The Chukchee tradition ... from the Čaˊan or Čaˊwan River" |
| Čaˊačêt | ckt | proposed |  |  | a vanished people of Chukchee tradition, named from the Chaun River, who spoke a language of their own | "The Chukchee tradition calls this people ... Čaˊačên"; the Čaˊačêt "spoke a language of their own" but the name is given in Chukchee tradition |
| Taˊn˙ñɪt | ckt | proposed |  | Reindeer Koryak | the plural; in the war tales the enemy, mostly these and sometimes the Russian Cossacks | "the Chukchee often call the Koryak Lɪˊê-taˊn˙ñɪt"; "words of Taˊn˙ñɪt" the Chukchee call them; used throughout Chukchee tales as the enemy tribe |
| Aˊtal | ckt xcv | proposed | aˊtal |  |  | the editor's ruling: the Chuvantzy's self-name, its two forms by "harmony of vowels existing in the Chukchee language" |
| eˊtel | ckt xcv | proposed | aˊtal |  |  | the editor's ruling: the Chuvantzy's self-name, its two forms by "harmony of vowels existing in the Chukchee language" |
| taˊnning | ipk | proposed |  | the Russians or for ships which pass by |  | "J. Murdoch says that even the Point Barrow Eskimo use the word taˊnning or taˊngin for the Russians" |
| taˊngin | ipk | proposed | taˊnning |  |  | "the Point Barrow Eskimo use the word taˊnning or taˊngin for the Russians or for ships" |
| leluˊᵋtvᴇt | ckt | proposed |  | ship; |  | Pacific-shore name list, Chukchee: Leluˊᵋtvɪlɪt (from leluˊᵋtvᴇt); literally “whisker-boat” |
| laˊlo-reˊmka | ypk | proposed |  |  | the Asiatic Eskimo term for the Russians, taken from the Chukchee for “bearded people” | "whence the Asiatic Eskimo term laˊlo-reˊmka" |
| pnauˊkun | ckt | proposed |  | “file” [literally, “whetting-stone”] |  | Chukchee name list: Pnauˊkulɪt from pnauˊkun |
| Keˊrek | ckt | proposed |  |  | the eastern branch of the Maritime Koryak, on the Pacific coast from Cape Anannon to Cape Barykoff | "are called Keˊrek" in the Chukchee list of names for neighbors; used as an ethnonym in Chukchee tales and passages; origin of the name "unknown" |
| qoraˊkɪ | kpy | proposed |  | (being) with reindeer |  | "qoraˊkɪ, of the southeastern Koryak dialect" |
| qaˊa-raˊmkɪt | ckt | proposed |  | Reindeer tribe |  | "Both Lamut and Tungus are called qaˊa-raˊmkɪt" in the Chukchee list |
| qor-êmtêˊ-qaˊa-raˊmkɪt | ckt | proposed |  | reindeer-carried Reindeer tribe |  | Chukchee name list for Lamut |
| oˊrwu-qaˊa-raˊmkɪt | ckt | proposed |  | sledge Reindeer tribe |  | Chukchee name list for Tungus and Yukaghir |
| veˊemɪlɪt | ckt | proposed |  | river people |  | Chukchee name list for the Yukaghir |
| êlh-aˊᵋttᴀm | ckt | proposed |  | white bone |  | Kolyma report: "the Chukchee wish to point out"; mispronunciation |
| aiˊwan | ckt | proposed |  | a maritime relative |  | "in the language of the Chaun Reindeer-men, aiˊwan čɪmčeˊkin means" |
| čɪmčeˊkin | ckt | proposed |  | relative |  | "in the language of the Chaun Reindeer-men"; 3-005 Chukchee kinship terms: “the near one” |
| Peˊekit | ckt | proposed |  |  | a derisive name for the inhabitants of the Eskimo village Nɵˊɵkan on East Cape | Chukchee names for Eskimo of Indian Point: "called simply Nɵˊɵkalɪt, or, with derision, Peˊekit" |
| Eiwhueˊlɪt | ckt | proposed |  | inhabitants of St. Lawrence Island |  | "The inhabitants of St. Lawrence Island are called Eiwhueˊlɪt"; Chukchee names, cf. 3-121 |
| Eiwhueˊn | ckt | proposed |  | St. Lawrence Island |  | "The Chukchee name for St. Lawrence Island, Eiwhueˊn" |
| Peˊek | ckt | proposed |  | East Cape |  | "East Cape is also commonly called Peˊek ... The Chukchee consider it to be derived from nɪpêˊwhaqên"; place in Chukchee tale 3-117 |
| nɪpêˊwhaqên | ckt | proposed |  | envious |  | "The Chukchee consider it to be derived from nɪpêˊwhaqên" |
| Roˊwtɪn | ckt | proposed |  |  | a cape on the Arctic Sea, according to Maydell formerly also called Peˊek | "The Chukchee call Cape Roˊwtɪn at present also Peeˊkiñei" |
| Peeˊkiñei | ckt | proposed |  | Mount Peˊek |  | "The Chukchee call Cape Roˊwtɪn at present also Peeˊkiñei" |
| yɪkɪˊrg̣ɪn | ckt | proposed |  | mouth |  | Chukchee name of the Diomede people from yɪkɪˊrg̣ɪn |
| añqaˊlɪn | ckt | proposed |  |  | the singular of añqaˊlɪt, “sea people” | "the Chukchee añqaˊlɪn" |
| nɪˊmɪḷu | kpy | proposed |  | maritime settlers |  | "the Koryak word for “maritime settlers,” nɪˊmɪḷu" |
| nɪˊmɪlɪt | ckt | proposed |  | inhabitants |  | "which in Chukchee takes the form nɪˊmɪlɪt" |
| nɪˊmnɪm | ckt | proposed |  | habitation |  | "Nɪm is the root of the noun nɪˊmnɪm" |
| Kīˊxmi | ypk | proposed |  | an inhabitant of Cape Prince of Wales, opposite East Cape |  | "Taken from the Asiatic Eskimo Kīˊxmi" |
| Kiˊñugmut | ipk | proposed |  | inhabitants of Cape Prince of Wales |  | "In their own language, the inhabitants of Cape Prince of Wales call themselves Kiˊñugmut" |
| Kuluˊsik | ypk | proposed |  | old iceberg |  | "Kuluˊči (Eskimo, Kuluˊsik" |
| Iqäˊlurun | ckt | proposed |  |  | a village of the Maritime Chukchee on the Arctic coast; the Eskimo name is Iqaˊluwhak | "Iqäˊlurun (Eskimo, Iqaˊluwhak)" Chukchee name with the Eskimo form given beside it |
| Iqaˊluwhak | ypk | proposed |  | fish of the species Gadus wachna |  | "Iqäˊlurun (Eskimo, Iqaˊluwhak)" |
| nɪˊxcak | ypk | proposed |  | ringed seal |  | "Nɪxcɪˊṛak (from nɪˊxcak" in the list of Eskimo forms "Compare, for instance, the following village names" |
| Čeˊwɪn | ckt | proposed | Čeˊwin |  |  | "Čeˊwɪn. / Caˊvik" in the Chukchee column of "Compare, for instance, the following village names" |
| Caˊvik | ypk | proposed |  | knife |  | "Čeˊwin (Eskimo, Caˊvik, “knife”)" |
| Ceˊčin | ckt | proposed |  |  | a village on the Pacific coast; the Eskimo name is Teˊsik | "Čeˊčin (Eskimo, Teˊsik)" Chukchee name, Eskimo form beside it |
| Krächoj | ypk | proposed |  |  | a man's name: an Eskimo chief of a legend, said to have emigrated across the sea to certain islands | the editor's ruling: "the Eskimo chief Krächoj", an Eskimo's name as Kuvaˊr's is; the spelling is Wrangell's, "the legend cited by Wrangell" |
| Vaiˊñê-qaˊa-raˊmkɪt | ckt | proposed |  | twilight Lamut |  | "the Chukchee tell a story about the Vaiˊñê-qaˊa-raˊmkɪt" |
| čɪˊmyɪčɪn | ckt | proposed |  | bitterness |  | "they prefer to make words of their own for new objects" ... "Thus they have for mustard, čɪˊmyɪčɪn" |
| piñ-wuˊrrɪn | ckt | proposed |  | powder-like |  | "Thus they have for mustard" ... "flour, piñ-wuˊrrɪn" "[Kolyma dialect]" of Chukchee |
| pin-tekiˊčhɪn | ckt | proposed |  | powder-meat |  | "Thus they have for mustard" ... "bread, pin-tekiˊčhɪn" |
| äˊᵋq-iˊmɪl | ckt | proposed |  | bad water |  | "rather than adopt the foreign names"; "brandy, äˊᵋq-iˊmɪl" |
| pɪlvɪˊntɪ-pnauˊkun | ckt | proposed |  | iron file … “metal whetting-stone” |  | "make words of their own for new objects"; "iron file, pɪlvɪˊntɪ-pnauˊkun" |
| piˊlhɪ-kuk | ckt | proposed |  | muzzle-pot |  | "coming from the civilized world"; "tea-kettle, piˊlhɪ-kuk" |
| vaᵋy-qaˊa-raˊmkɪt | ckt | proposed |  | grass Lamut |  | "the Chukchee call them vaᵋy-qaˊa-raˊmkɪt" |
| Piˊlhäqäi | ckt | proposed |  | Pitlekai | a place on the Arctic Sea for which average temperatures are given | "The average temperature at Piˊlhäqäi (Pitlekai)" a Chukchee coast place in a book on the Chukchee |
| Oˊnmɪlɪn | ckt | proposed |  | the inland one |  | "The groups of Reindeer Chukchee are as follows"; "The Oˊnmɪlɪn (“the inland one”) Group" |
| Utteˊg̣nɪčen | ckt | proposed |  | Big River | a southern affluent of the Anadyr with Reindeer Chukchee camps along it; the English is of the Russians' name | "The groups of Reindeer Chukchee are as follows"; "The camps along the river Utteˊg̣nɪčen" |
| teg̣reˊtɪlɪt | ckt | proposed |  | those coming down [the river] |  | "Perhaps this is a distorted form of the word teg̣reˊtɪlɪt" among names of Chukchee divisions |
| eig̣ɪˊs˙qɪlɪt | ckt | proposed |  | westerners |  | "the divisions of the Reindeer Chukchee call each other eig̣ɪˊs˙qɪlɪt" |
| aivaˊʟaᵋt | ckt | proposed |  | easterners |  | "the divisions of the Reindeer Chukchee call each other" ... "aivaˊʟaᵋt" |
| aivaˊʟat | ckt | proposed |  | inhabitants of the Pacific coast | what all the inland and Arctic Chukchee call them | "are called Aivaˊʟat by all the inland and Arctic Chukchee" |
| aiˊg̣-êpu | ckt | proposed |  | windward |  | "with aivaˊʟat (from aiˊg̣-êpu" a Chukchee name |
| Aivaˊʟat | ckt | proposed | aivaˊʟat |  |  | "are called Aivaˊʟat by all the inland and Arctic Chukchee" |
| Eig̣ɪˊs˙qɪlɪt | ckt | proposed | eig̣ɪˊs˙qɪlɪt |  |  | "whom they, in their turn, call indiscriminately Eig̣ɪˊs˙qɪlɪt" by "the inland and Arctic Chukchee" |
| Uˊnmɪ-nuteˊkinet | ckt | proposed |  | those from the inland country |  | "are called by the more eastern people Uˊnmɪ-nuteˊkinet" of the Reindeer Chukchee camps |
| Geëk | ckt | proposed |  |  | a land by the mouth of the Anadyr, on whose low sandy shore the village Veᵋñ formerly lay | "In former times the Chukchee village lay nearer the open sea, on the low sandy shore of Geëk Land" |
| Wuˊkwên | ckt | proposed |  | stony |  | "The villages on the Pacific coast are as follows" under CHUKCHEE; "Cape Wuˊkwên" |
| Teˊpän | ckt | proposed | Teˊpqän |  |  | "These islands are called by the Chukchee Teˊpän in the Pacific dialect" |
| Teˊpqän | ckt | proposed |  | Long, narrow islands or spits … low straight coast | the Arctic-dialect name of the sand spits along the shore; also a village of the Maritime Chukchee on the Arctic coast | "and Teˊpqän in the Arctic dialect"; "These islands are called by the Chukchee" |
| Čečiˊkin | ckt | proposed |  |  | the first word of Čečiˊkin quˊim, the Chukchee name of Čeˊčin Bay | "Čeˊčin (Eskimo, Teˊsik)" ... "(Čečiˊkin quˊim, i. e., Čeˊčin Bay)" Chukchee name |
| quˊim | ckt | proposed |  |  | the second word of Čečiˊkin quˊim, the Chukchee name of Čeˊčin Bay | "(Čečiˊkin quˊim, i. e., Čeˊčin Bay)" the Chukchee name beside "Čeˊčin (Eskimo, Teˊsik)" |
| Alaˊyon | ckt | proposed |  | the summer place |  | "Alaˊyon (“the summer place”)" a Chukchee village; "The people from here northward are Chukchee" |
| Ilhiˊnin | ckt | proposed |  |  | a village of the Maritime Chukchee on the Pacific coast, north of Indian Point | "The people from here northward are Chukchee" |
| Čeˊwin | ckt | proposed |  |  | a village of the Maritime Chukchee on the Pacific coast; the Eskimo name is Caˊvik | "Čeˊwin (Eskimo, Caˊvik, “knife”)" Chukchee name, Eskimo form beside it |
| Iˊᵋčen | ckt | proposed |  |  | a village of the Maritime Chukchee on the Arctic coast; the Eskimo name is Iˊčak | "Iˊᵋčen (Eskimo, Iˊčak)" Chukchee name, Eskimo form beside it |
| Iˊčak | ypk | proposed |  |  | the Eskimo name of the Chukchee village Iˊᵋčen | "Iˊᵋčen (Eskimo, Iˊčak)" |
| Čeiˊtun | ckt | proposed |  |  | a village of the Maritime Chukchee on the Arctic coast; the Eskimo name is Čaˊxtuk | "Čeiˊtun (Eskimo, Čaˊxtuk)" Chukchee name, Eskimo form beside it |
| Čaˊxtuk | ypk | proposed |  |  | the Eskimo name of the Chukchee village Čeiˊtun | "Čeiˊtun (Eskimo, Čaˊxtuk)" |
| Čečaˊñik | ypk | proposed |  |  | the Eskimo name of the Chukchee village Čêčaˊñɪn | "Čêčaˊñɪn (Eskimo, Čečaˊñik)" |
| Neˊte-keˊñičvun | ckt | proposed |  | the curve of Neˊten |  | "Neˊte-keˊñičvun (“the curve of Neˊten”)" on the Arctic coast where "all the villages belong to the Chukchee tribe" |
| Neˊten | ckt | proposed |  |  | a village of the Maritime Chukchee on the Arctic coast (Eskimo Naˊtak); also a land near Cape Peˊek where a fort was made | "Neˊten (Eskimo, Naˊtak)" Chukchee name, Eskimo form beside it |
| Anoˊrmik | ypk | proposed |  |  | the Eskimo name of the Chukchee village Enuˊrmin | "Enuˊrmin (Eskimo, Anoˊrmik)" |
| Naˊtak | ypk | proposed |  |  | the Eskimo name of the Chukchee village Neˊten | "Neˊten (Eskimo, Naˊtak)" |
| Nat-ᴇnmɪtaˊhɪn | ckt | proposed |  | cliff’s end of Neˊten |  | "Nat-ᴇnmɪtaˊhɪn (“cliff’s end of Neˊten”)" no Eskimo form given, a Chukchee village name |
| Imɪˊlᴇ | ckt | proposed |  | the whole one |  | Pacific-coast village on the list where "the people from here northward are Chukchee"; "Imɪˊlᴇ (“the whole one”)" |
| Mäˊᵋmi-piˊlhɪn | ckt | proposed |  | mouth of Mäˊᵋmi |  | Chukchee village on the Chukchee-shore list; "Mäˊᵋmi-piˊlhɪn (“mouth of Mäˊᵋmi”)" |
| Paloˊnnan | ckt | proposed |  |  | a village of the Maritime Chukchee on the Arctic coast, where only one house was left, the others having turned to reindeer-breeding | "The other inhabitants had turned to reindeer-breeding"; "Paloˊnnan: 1 house" |
| Velkäˊl-tɪnuˊp | ckt | proposed |  | jaw hill |  | Chukchee village; "Velkäˊl-tɪnuˊp (“jaw hill”)" |
| Neˊs˙qᴀqäi | ckt | proposed |  | little Neˊs˙qᴀn |  | Chukchee village; "Neˊs˙qᴀqäi (“little Neˊs˙qᴀn”)" |
| Irg̣uᵋnnuˊp | ckt | proposed |  | pointed hill |  | Chukchee village; "Irg̣uᵋnnuˊp (“pointed hill”)" |
| Yɪˊnřɪlɪn | ckt | proposed |  | having steep hills |  | Chukchee village; "Yɪˊnřɪlɪn (“having steep hills”)" |
| Piˊlhɪn | ckt | proposed |  | mouth |  | Chukchee village, "The other inhabitants had turned reindeer-breeders"; "Piˊlhɪn (“mouth”)" |
| Waˊñka | ckt | proposed |  | walrus-tusk |  | Chukchee stem under the village name; "derived from Waˊñka, “walrus-tusk”" |
| Notaˊ-tɪˊmlɪn | ckt | proposed |  | close to the land |  | Chukchee village; "Notaˊ-tɪˊmlɪn (“close to the land”)" |
| Reᵋn | ckt | proposed |  | food |  | Chukchee village, "All the other inhabitants had turned reindeer-breeders"; "Reᵋn (“food”)" |
| Yaˊqan | ckt | proposed |  |  | a village of the Maritime Chukchee on the Arctic coast | Chukchee village on the Arctic coast among the villages "Nordquist, 5 houses"; "Yaˊqan: 3 houses" |
| Um-Kutuˊwg̣i | ckt | proposed |  | Stout Kutuˊwg̣i. |  | Chukchee nickname among the Chukchee; "he received the nickname Um-Kutuˊwg̣i" |
| Kutuˊwg̣i | ckt | proposed |  |  | a man's name: a rather portly man, nicknamed Um-Kutuˊwg̣i | "“Stout Kutuˊwg̣i.”" within the nickname "he received the nickname Um-Kutuˊwg̣i" |
| g̣ɪʟ̣oˊta-raˊmkɪn | ckt | proposed |  | the sweating-people |  | "the Reindeer Chukchee call themselves, half facetiously" |
| kaˊmčɪ | ckt | proposed |  | curly |  | "Several Reindeer Chukchee that I met" had the surname; "“curly” (kaˊmčɪ)" |
| Yaˊtirg̣ɪn | ckt | proposed |  |  | a man’s name, borne by several men in the book; one is the husband of the transformed shaman Tiluˊwg̣i | Chukchee personal name in every context, e.g. "“Curly Yaˊtirg̣ɪn” (Kaˊmčɪ-Yaˊtirg̣ɪn)" and "Yaˊtirg̣ɪn’s father was Gêlaˊɪrg̣ɪn" |
| Kaˊmčɪ-Yaˊtirg̣ɪn | ckt | proposed |  | Curly Yaˊtirg̣ɪn |  | Chukchee nickname of a Reindeer Chukchee: "“Curly Yaˊtirg̣ɪn” (Kaˊmčɪ-Yaˊtirg̣ɪn)" |
| ñaus˙qaˊtɪčhɪn | ckt | proposed |  | large woman, large pelvis, long braids |  | Chukchee formula of praise: "(ñaus˙qaˊtɪčhɪn, ñoiˊñɪčhɪn, kɪttaˊlčɪñɪn)"; "The Reindeer Chukchee assert that their young people" |
| ñoiˊñɪčhɪn | ckt | proposed |  | large pelvis |  | part of the Chukchee formula "(ñaus˙qaˊtɪčhɪn, ñoiˊñɪčhɪn, kɪttaˊlčɪñɪn)" |
| kɪttaˊlčɪñɪn | ckt | proposed |  | long braids |  | part of the Chukchee formula "ñoiˊñɪčhɪn, kɪttaˊlčɪñɪn)" |
| êčvaˊk-äᵋʟaˊ | ckt | proposed |  | the fawn-mother |  | "the Chukchee hold to the idea that early mar-"; "the language contains a special term for them, êčvaˊk-äᵋʟaˊ" |
| tɪkêˊ-vaˊg̣lɪñɪn | ckt | proposed |  | smell-grass |  | "The Chukchee name for them is tɪkêˊ-vaˊg̣lɪñɪn" |
| Qɪˊmɪqäi | ckt | proposed |  | Little Worm |  | "Khamakhei is the Chukchee name Qɪˊmɪqäi" |
| nɪñɪˊrñuqin | ckt | proposed |  | too rich |  | Chukchee term in a chapter on the Chukchee; "a special term for the taste of food that is excessively fat and sweet, — nɪñɪˊrñuqin" |
| niˊlhᴀqin | ckt | proposed |  | white |  | "colors are white (niˊlhᴀqin)" |
| nuˊuqin | ckt | proposed |  | black |  | "black (nuˊuqin)" |
| nɪčêˊʟ̣oqên | ckt | proposed |  | red |  | "The Chukchee scale of colors is also somewhat peculiar"; "red (nɪčêˊʟ̣oqên)" |
| čêvaˊro | ckt | proposed |  | gray |  | "The Chukchee scale of colors is also somewhat peculiar"; "gray (čêvaˊro)" |
| ɪplɪˊlɪ | ckt | proposed |  | yellowish |  | "“yellowish” (ɪplɪˊlɪ)" |
| nŭwtɪčɪˊrrᴀqên | ckt | proposed |  | Weed-like |  | color terms of "the Chukchee scale of colors"; "“Weed-like” (nŭwtɪčɪˊrrᴀqên)" |
| n-uwaˊla-nŭwtɪčɪˊrrᴀqên | ckt | proposed |  | Black weed-like |  | color terms of "the Chukchee scale of colors"; "“Black weed-like” (n-uwaˊla-nŭwtɪčɪˊrrᴀqên)" |
| nɪ-lêlê-pêraˊqên | ckt | proposed |  | gall-like |  | "in the Chukchee eye, have the color of gall (nɪ-lêlê-pêraˊqên" |
| nɪ-čêˊra-pêraˊqên | ckt | proposed |  | Ochre-like |  | color terms of "the Chukchee eye"; "“Ochre-like” (nɪ-čêˊra-pêraˊqên)" |
| n-êˊlhɪ-nŭwtɪčɪˊrrᴀqên | ckt | proposed |  | White weed-like |  | color terms "to them light green"; "“White weed-like” (n-êˊlhɪ-nŭwtɪčɪˊrrᴀqên)" |
| aˊtal | ckt xcv | proposed |  | Chuvantzy; |  | Chukchee name for syphilis, "The Chukchee regard it as indigenous, though its name (aˊtal-vaˊɪrg̣ɪn"; also "Aˊtal (eˊtel)² is the name these people give to themselves" (Chuvantzy, p. 39) |
| vaˊɪrg̣ɪn | ckt | proposed |  | substance |  | "With proper phonetical change, vaˊɪrg̣ɪn of the Chukchee becomes" Koryak vahɪˊyñɪn; always the Chukchee word |
| kuˊrg̣u | ckt | proposed |  | subject to shunning |  | Chukchee usage on syphilitics: "“subject to shunning” (kuˊrg̣u lɪˊn˙yo)" |
| lɪˊn˙yo | ckt | proposed |  | subject to shunning |  | Chukchee usage on syphilitics: "“subject to shunning” (kuˊrg̣u lɪˊn˙yo)" |
| t-ᵉiᵋñinnuˊpet˙-hɪt | ckt | proposed |  | I [immerse] you to the instep | said by the winner in a Chukchee children’s game, each point of which “immerses” the loser one degree deeper into syphilis | "among the Reindeer Chukchee of the Kolyma, the children have a game"; "t-ᵉiᵋñinnuˊpet˙-hɪt (“I [immerse] you to the instep”)" |
| t-ɪmɪpčaˊk-g̣ɪt | ckt | proposed |  | I [immerse] you to the boot-tops | said by the winner in a Chukchee children’s game, each point of which “immerses” the loser one degree deeper into syphilis | "among the Reindeer Chukchee of the Kolyma, the children have a game"; "t-ɪmɪpčaˊk-g̣ɪt (“I [immerse] you to the boot-tops”)" |
| Iteˊyun | ckt | proposed |  | “spirit” of epilepsy | one of the Chukchee “ground-spirits”; also the name of a nervous disease akin to epilepsy | "Another of the “ground-spirits” is Iteˊyun" |
| ilhɪteuˊkä-reˊmkɪn | ckt | proposed |  | the not-washing people |  | "They often call themselves “the not-washing people” (ilhɪteuˊkä-reˊmkɪn)"; Chukchee self-name |
| Tuˊrkew | ckt | proposed |  |  | a man’s name: a man well known in the Anui country, piebald from the skin disease taˊɪrg̣ɪn | Chukchee man "well known in the Anui country"; "A man named Tuˊrkew" |
| Keliˊlɪ-Tuˊrkew | ckt | proposed |  | Spotted Tuˊrkew |  | Chukchee nickname: "received the name of Keliˊlɪ-Tuˊrkew (“Spotted Tuˊrkew”)" |
| eˊñeñ | ckt | proposed |  | shamanistic spirit |  | "have received the name eˊñeñ"; "Individual shamans among the Chukchee are called" |
| eñeˊñɪlɪn | ckt | proposed |  | having eˊñeñ |  | "the shaman is called eñeˊñɪlɪn (“having eˊñeñ”)" |
| Raˊlɵ | ckt | proposed |  | blended together |  | "is the ordinary Chukchee term to describe intertribal relations" |
| g̣eneˊʟ̣eet | ckt | proposed |  | blended together |  | "is the ordinary Chukchee term to describe intertribal relations" |
| Ñĭroˊn | ckt | proposed |  |  | a man’s name: a Reindeer Chukchee acquaintance of the author’s, a man of violent temper | Chukchee man: "one of my Chukchee acquaintances, named Ñĭroˊn" |
| maraˊ-ñaˊus˙qattê | ckt | proposed |  | quarrelling women |  | "Some women bear a special name on account of their violent temper" |
| qɪvr | ckt | proposed |  | hasty |  | "The Chukchee, when angry, growls"; epithet of Chukchee men |
| Aᵋmuˊlin | ckt | proposed |  |  | a man’s name, cited with the epithet “hasty” | "Hasty Aᵋmuˊlin" a Chukchee man's name in a Chukchee chapter |
| Qɪvr-Aᵋmuˊlin | ckt | proposed |  | Hasty Aᵋmuˊlin | a man’s name with its epithet | "(Qɪvr-Aᵋmuˊlin)" Chukchee personal name; "The Chukchee, when angry, growls" |
| Yekuˊtku | ckt | proposed |  |  | a man’s name: a rich reindeer-breeder near Cape Erri, killed by his son and nephew | "the rich reindeer-breeder Yekuˊtku" near Cape Erri, Chukchee camp |
| Aiñanwaˊt | ckt | proposed |  |  | a man’s name: a Reindeer Chukchee of the Kolyma country who lived two years with the author and helped in his work | "An old man named Aiñanwaˊt, who had lived with me"; "Reindeer Chukchee man of the Kolyma Country" |
| Kaˊtɪk | ckt | proposed |  |  | a man’s name: a man who told the author he did not want to live any longer | "I spoke with a man named Kaˊtɪk"; Chukchee informant |
| tɪ-tuleˊerkɪn | ckt | proposed |  | I steal |  | "There is in the language, besides the usual word for stealing, tɪ-tuleˊerkɪn" |
| tɪ-ng̣ɪntɪweˊerkɪn | ckt | proposed |  | I abstract; |  | "still another, rather euphemistic term, tɪ-ng̣ɪntɪweˊerkɪn" |
| Latuˊwg̣ê | ckt | proposed |  |  | a man’s name: a man nicknamed “Necklaced” after a theft | "Necklaced Latuˊwg̣ê" a Chukchee man's nickname-name in a Chukchee chapter |
| Êˊnnɪčhɪ-Latuˊᵋwg̣ê | ckt | proposed |  | Necklaced Latuˊwg̣ê | a man’s derisive name, given because he stole half-cooked entrails and wound them round his neck | "“Necklaced Latuˊwg̣ê” (Êˊnnɪčhɪ-Latuˊᵋwg̣ê)" Chukchee name |
| t-rɪˊlhɪrkɪn | ckt | proposed |  | I finger |  | "The word for counting means literally"; Chukchee counting |
| rɪˊlhɪt | ckt | proposed |  |  | the second word of Ter rɪˊlhɪt? (“How many fingers?”), the way of asking “How many?” | "“How many fingers?” (Ter rɪˊlhɪt?)" Chukchee counting question |
| mɪˊʟɪñên | ckt | proposed |  | five |  | "The numbers proceed in the way usual to many primitive languages" Chukchee numerals |
| mɪng̣ɪˊʟɪñɪn | ckt | proposed |  | hand |  | "mɪˊʟɪñên (“five”) is shortened from mɪng̣ɪˊʟɪñɪn" |
| mɪng̣ɪˊtkên | ckt | proposed |  | ten |  | "mɪng̣ɪˊtkên (“ten”) signifies"; Chukchee numerals |
| kɪlhɪˊnkɪn | ckt | proposed |  | fifteen |  | "kɪlhɪˊnkɪn (“fifteen”) is probably contracted" |
| g̣ɪtkaˊlhɪkên | ckt | proposed |  | belonging to the foot |  | "contracted from g̣ɪtkaˊlhɪkên"; Chukchee numerals |
| qliˊkkin | ckt | proposed |  | twenty |  | "qliˊkkin (“twenty”) signifies"; Chukchee numerals |
| qlaˊul | ckt | proposed |  | man |  | "The word qlaˊul (“man”) is also used frequently for “twenty.”" |
| qlik-qliˊkkin | ckt | proposed |  | twenty scores |  | "the limit of enumeration is “twenty scores” (qlik-qliˊkkin)"; "the Chukchee knowledge of counting" |
| g̣ɪyeuˊ-teˊhɪn | ckt | proposed |  | knowledge limit |  | "All numbers above this are called “knowledge limit”" |
| Maiˊñɪ-qlaˊul | ckt | proposed |  |  | a man’s name: a rich reindeer-breeder from the Dry Anui | "one Maiˊñɪ-qlaˊul, a rich reindeer-breeder from the Dry Anui"; Chukchee reindeer-breeder |
| qaˊa-vaˊɪrg̣ɪn | ckt | proposed |  | reindeer substance; |  | "among the Chukchee they can occur only exceptionally" |
| yiˊᵋlhɪn | ckt | proposed |  | moons |  | "the Chukchee method of dividing the year" |
| yuˊᵋtir | ckt | proposed |  | moon interval |  | "“moon interval” (yuˊᵋtir)"; Chukchee year-division |
| ɪnp-luˊwleñ-yiˊᵋlhɪn | ckt | proposed |  | old-buck month |  | "The Maritime Chukchee use the same table of months" |
| Čačanloˊrg̣ɪn | ckt | proposed |  | cold udder [month] |  | "Čačanloˊrg̣ɪn (“cold udder [month]”)" in the Chukchee month table |
| Lêˊê-loˊrg̣ɪn | ckt | proposed |  | genuine udder [month] |  | "Lêˊê-loˊrg̣ɪn (“genuine udder [month]”)" in the Chukchee month table |
| G̣roˊ-êˊᵋlhɪn | ckt | proposed |  | calving month |  | "G̣roˊ-êˊᵋlhɪn (“calving month”)" in the Chukchee month table |
| Taˊwtɪñ-yêˊᵋlhɪn | ckt | proposed |  | making-leaves month |  | "Taˊwtɪñ-yêˊᵋlhɪn (“making-leaves month”)" in the Chukchee month table |
| Om-yêˊᵋlhɪn | ckt | proposed |  | warm month |  | "Om-yêˊᵋlhɪn (“warm month”)" in the Chukchee month table |
| Aˊno-yêˊᵋlhɪn | ckt | proposed |  | summer month |  | "Aˊno-yêˊᵋlhɪn (“summer month”)" in the Chukchee month table |
| Neǰ-iˊᵋlhɪn | ckt | proposed |  | rubbing-off-velvet [antlers] month |  | "Neǰ-iˊᵋlhɪn (“rubbing-off-velvet [antlers] month”)" in the Chukchee month table |
| Eleˊ-yiˊᵋlhɪn | ckt | proposed |  | midsummer month |  | "Eleˊ-yiˊᵋlhɪn (“midsummer month”)" in the Chukchee month table |
| Ñeˊrg̣eǰ-iˊᵋlhɪn | ckt | proposed |  | light-frost month |  | "Ñeˊrg̣eǰ-iˊᵋlhɪn (“light-frost month”)" in the Chukchee month table |
| G̣ɪthaˊ-êˊᵋlhɪn | ckt | proposed |  | autumn month |  | "G̣ɪthaˊ-êˊᵋlhɪn (“autumn month”)" in the Chukchee month table |
| ɪlv-eiˊñe-yiˊᵋlhɪn | ckt | proposed |  | wild-reindeer rutting month |  | "called also ɪlv-eiˊñe-yiˊᵋlhɪn" |
| Yaraˊučɪn | ckt | proposed |  |  | the eleventh month of the Chukchee year, probably named from Yaˊraw (“muscles of the back”) | "This month is also called by the Chukchee"; Chukchee month 11 against Koryak "yaraˊwučɪn" |
| Yaˊraw | ckt | proposed |  | muscles of the back |  | "probably from Yaˊraw (“muscles of the back”)" in the Chukchee month table |
| yaraˊwučɪn | kpy | proposed |  |  | the form of the month name Yaraˊučɪn among the Koryak of the western shore of Kamchatka | "found among the Koryak of the western shore of Kamchatka in the form yaraˊwučɪn" |
| Tuˊr-eᵋče | ckt | proposed |  | new-snow cover |  | "This month is also called by the Chukchee Tuˊr-eᵋče" |
| Quˊuleǰ-iˊᵋlhɪn | ckt | proposed |  | shrinking [days] month |  | "Quˊuleǰ-iˊᵋlhɪn (“shrinking [days] month”)" in the Chukchee month table |
| Emyiˊrɪk | ckt | proposed |  | in the extending [of the days] |  | "Emyiˊrɪk (“in the extending [of the days]”)" among the Chukchee seasons |
| Ureˊtvik | ckt | proposed |  | in the lengthening |  | "Ureˊtvik (“in the lengthening”)" among the Chukchee seasons |
| Niwleˊwkɪ | ckt | proposed |  | during [the days] growing long |  | "Niwleˊwkɪ (“during [the days] growing long”)" among the Chukchee seasons |
| Am-g̣roˊkĭ | ckt | proposed |  | in the calving [time] |  | "Am-g̣roˊkĭ (“in the calving [time]”)" among the Chukchee seasons |
| Tur-eleˊtvuk | ckt | proposed |  | in the new summer growing |  | "Tur-eleˊtvuk (“in the new summer growing”)" among the Chukchee seasons |
| Kɪˊtkɪtɪk | ckt | proposed |  | in the first summer |  | "Kɪˊtkɪtɪk (“in the first summer”)" among the Chukchee seasons |
| Aˊnok | ckt | proposed |  | in the second summer |  | "Aˊnok (“in the second summer”)" among the Chukchee seasons |
| Eˊlek | ckt | proposed |  | in the middle summer |  | "The Maritime Chukchee use the same table of months"; "Eˊlek (“in the middle summer”)" |
| Êh-ɪˊntok | ckt | proposed |  | with the fresh air going out |  | "The Maritime Chukchee use the same table of months"; "Êh-ɪˊntok (“with the fresh air going out”)" |
| Ñerg̣eˊrɪk | ckt | proposed |  | with the first light frost |  | "The Maritime Chukchee use the same table of months"; "Ñerg̣eˊrɪk (“with the first light frost”)" |
| Tur-äᵋleˊtɪk | ckt | proposed |  | with the new snow |  | "In ordinary talk the names of the months are often replaced by those of the seasons"; "Tur-äᵋleˊtɪk (“with the new snow”)" |
| G̣ɪthaˊk | ckt | proposed |  | in the fall |  | "In ordinary talk the names of the months are often replaced by those of the seasons"; "G̣ɪthaˊk (“in the fall”)" |
| Läᵋleˊñkɪ | ckt | proposed |  | in the winter |  | "In ordinary talk the names of the months are often replaced by those of the seasons"; "Läᵋleˊñkɪ (“in the winter”)" |
| Yawrɪˊna | ckt | proposed |  | in the next year |  | "The following are most frequently employed"; "The Chukchee language is rich in words" |
| Cêʟ̣oˊ-maˊᵋqɪm | ckt | proposed |  | copper arrow |  | "The Chukchee name for the star Aldebaran is" |
| čêˊʟ̣očêl | ckt | proposed |  | something red, copper. |  | "The same word for “copper,” with proper phonetic change, is repeated in several Koryak dialects"; "čêˊʟ̣očêl signifying “something red, copper.”" |
| ᴇlpuˊrɪrkɪn | ckt | proposed |  | to exchange |  | "In olden times the Chukchee applied to the trade simply the verb ᴇlpuˊrɪrkɪn" |
| viliˊurkɪn | ckt | proposed |  | to trade |  | "The modern language has a special word, viliˊurkɪn"; chapter is the Chukchee trade |
| viˊlvil | ckt | proposed |  | goods |  | "with many derivatives, such as viˊlvil"; "This word, in Koryak, with the proper phonetic change, is viliˊvikɪn" (Koryak is the variant) |
| vêlɪˊtko-qlaˊul | ckt | proposed |  | merchant |  | "with many derivatives, such as viˊlvil (“goods”), vêlɪˊtko-qlaˊul" |
| viliˊvikɪn | kpy | proposed |  | to make peace with |  | "This word, in Koryak, with the proper phonetic change, is viliˊvikɪn" |
| Aˊᵋttɪ-kavraˊlɪt | ckt | proposed |  | Dog-kavraˊlɪt. | people from the maritime villages who came by dog-sledge to the Anui fair; kavraˊlɪt (“those going around”) are a class of travelling traders | "from the Chukchee word kavraˊlɪt (“those going around”)" on the page where kavraˊlɪt is introduced; "These were called Aˊᵋttɪ-kavraˊlɪt" |
| Iˊrg̣u-ñei | ckt | proposed |  | pointed mountain |  | "the mountain Iˊrg̣u-ñei (“pointed mountain”)" near the fair "chiefly for the Telqäˊp Chukchee" |
| Vaˊkarena | ckt | proposed |  |  | a small village on the Middle Anadyr where a fair was held | "in the small village of Vaˊkarena, on the Middle Anadyr, for the Oˊnmɪlɪn"; a Chukchee fair, place of the book's own world |
| ačaiˊkᴇlat | ckt | proposed |  | tea-shunners |  | "derided by their neighbors as “tea-shunners” (ačaiˊkᴇlat)" in the passage on Chukchee trade |
| Kuvaˊr | ypk | proposed |  |  | a man’s name: an Eskimo trader of Indian Point, the richest man on the Chukchee Peninsula | the editor's ruling, a Yupik name: "Kuvaˊr, it is true, is an Eskimo"; "the Eskimo trader at Indian Point"; the name of an Eskimo man, no language named for it |
| t-ñɪrkeˊurkɪn | ckt | proposed |  | I go to the country about East Cape for trade |  | "Inland trade among the Chukchee"; "a special term for this journey, t-ñɪrkeˊurkɪn" |
| viˊlɪnřɪr | ckt | proposed |  | property held for sale |  | "Inland trade among the Chukchee"; "have a special name, viˊlɪnřɪr" |
| keliˊtul | ckt | proposed |  | a piece of variegated |  | "The Reindeer people have not even a word for it, and call it keliˊtul" |
| manêˊman | ckt | proposed |  | money |  | "The Maritime Chukchee call it manêˊman"; gloss: from English “money” |
| Tñeˊs˙qᴀn | ckt | proposed |  | Top of the Dawn | in the shamans’ speech a division of the Morning-Dawn; also a man’s name, a wealthy trader of Uweˊlen | "The name Tñeˊs˙qᴀn is Chukchee"; also the shamans' “Top of the Dawn” |
| anqaˊtɵl | ckt | proposed |  | sea-meat |  | "The Reindeer Chukchee are represented as a semi-maritime tribe"; "liking for sea-meat (anqaˊtɵl)" |
| Eiˊheli | ckt | proposed |  |  | a man’s name: a rich Reindeer Chukchee herdsman who held the office of “principal chief,” among whose herds the author stayed | "the camp of Eiˊheli"; "“the so-called general chief of the Chukchee,”"; a Chukchee chief |
| Amraˊkwurg̣ɪn | ckt | proposed |  |  | a man’s name: the father of Eiˊheli, a rich herdsman chosen as “principal chief” of the Chukchee | "Amraˊkwurg̣ɪn, the chief of the Reindeer Chukchee"; "Eiˊheli, the son of Amraˊkwurg̣ɪn" |
| tɪmñêˊ-qor | ckt | proposed |  | ordinary reindeer |  | "The Chukchee reindeer (tɪmñêˊ-qor, “ordinary reindeer”)" |
| waˊwa-qor | ckt | proposed |  | Lamut reindeer |  | "different from the Lamut reindeer (waˊwa-qor or waˊwaq)"; set beside the Chukchee reindeer in the Chukchee reindeer-breeding chapter; book names no other language for it |
| waˊwaq | ckt | proposed |  | Lamut reindeer |  | "different from the Lamut reindeer (waˊwa-qor or waˊwaq)"; set beside the Chukchee reindeer in the Chukchee reindeer-breeding chapter; book names no other language for it |
| rɪteˊqäu | ckt | proposed |  | offspring of the wild buck and the tame doe | a cross-bred reindeer | "The Chukchee assert that the first cross-bred generation of rɪteˊqäu"; "is called rɪteˊqäu" |
| ɪˊčve-teiˊkɪn | ckt | proposed |  | wild reindeer made |  | "the rɪteˊqäu buck and the tame doe, ɪˊčve-teiˊkɪn"; "Sometimes the Chukchee" |
| Teñ-uweˊlᴇ | ckt | proposed |  | quite black |  | "The Chukchee distinguish the following colors of reindeer-skin" |
| Čêˊčhên-yaˊqɪlhɪn | ckt | proposed |  | under-leg grayish |  | "The Chukchee distinguish the following colors of reindeer-skin" |
| Uuˊrg̣ɪlɪn | ckt | proposed |  | black hair tipped |  | "The Chukchee distinguish the following colors of reindeer-skin" |
| Čêvaˊro | ckt | proposed |  | gray |  | "The Chukchee distinguish the following colors of reindeer-skin" |
| Êlhɪ-čêvaˊro | ckt | proposed |  | gray with white |  | "The Chukchee distinguish the following colors of reindeer-skin" |
| yiᵋlɪ-luᵋˊ | ckt | proposed |  | moon-faced, |  | "The Chukchee distinguish the following colors of reindeer-skin" |
| Uw-yaˊqᴀčhɪn | ckt | proposed |  | black, under-leg grayish |  | "The Chukchee distinguish the following colors of reindeer-skin" |
| ɪᵋˊpɪrg̣ɪn | ckt | proposed |  | yellowish hair tipped |  | "The Chukchee distinguish the following colors of reindeer-skin" |
| Yaˊqɪlhɪn | ckt | proposed |  | under-leg grayish |  | "The Chukchee distinguish the following colors of reindeer-skin" |
| Uuᵋplɪˊlᴇ | ckt | proposed |  | black yellowish |  | "The Chukchee distinguish the following colors of reindeer-skin" |
| Yɪˊhɪlhɪn | ckt | proposed |  | whitish |  | "The Chukchee distinguish the following colors of reindeer-skin" |
| ɪᵋplɪˊlᴇ | ckt | proposed |  | yellowish |  | "The Chukchee distinguish the following colors of reindeer-skin" |
| Êˊlhar | ckt | proposed |  | white fox |  | "The Chukchee distinguish the following colors of reindeer-skin" |
| Ilh-ɪᵋplɪˊlᴇ | ckt | proposed |  | whitish yellow |  | "The Chukchee distinguish the following colors of reindeer-skin" |
| Ilhɪ-lileˊ | ckt | proposed |  | white-eyed |  | "The Chukchee distinguish the following colors of reindeer-skin" |
| Elveˊek | ckt | proposed |  | one hind-leg in white stocking |  | "The Chukchee distinguish the following colors of reindeer-skin" (list continues on next page) |
| Keliˊlɪn | ckt | proposed |  | spotted |  | "The Chukchee distinguish the following colors of reindeer-skin" (list continues on next page) |
| Keˊmg̣ekem | ckt | proposed |  | both hind-legs in white stockings |  | Chukchee reindeer colour list; "Keˊmg̣ekem (“both hind-legs" |
| Rew-ᵉiˊᵋtɪn | ckt | proposed |  | ptarmigan-neck |  | Chukchee reindeer colour list; "Rew-ᵉiˊᵋtɪn (“ptarmigan-neck”" |
| ᵉIᵋñɪt-qeˊñu | ckt | proposed |  | nose-tip white |  | Chukchee reindeer colour list; "ᵉIᵋñɪt-qeˊñu (“nose-tip white”" |
| ɪᵋplɪˊlɪ-qeˊñu | ckt | proposed |  | yellowish gray mixed with white |  | Chukchee reindeer colour list; "ɪᵋplɪˊlɪ-qeˊñu (“yellowish gray mixed with" |
| Arê-qaˊño | ckt | proposed |  | groin white mixed with brown |  | Chukchee reindeer colour list; "Arê-qaˊño (“groin white mixed with brown”" |
| Rɪˊččit-qeˊñu | ckt | proposed |  | belt white mixed with brown |  | Chukchee reindeer colour list; "Rɪˊččit-qeˊñu (“belt white mixed with brown”" |
| ɪᵋplɪˊlɪ-keliˊlɪn | ckt | proposed |  | yellowish gray spotted with white |  | Chukchee reindeer colour list; "ɪᵋplɪˊlɪ-keliˊlɪn (“yellowish gray spotted with" |
| Qeˊñu | ckt | proposed |  | white mixed with brown |  | Chukchee reindeer colour list; "Qeˊñu (“white mixed with brown”" |
| Meiˊñɪ-qeˊñu | ckt | proposed |  | “very much qeˊñu,” i. e., more white than brown |  | Chukchee reindeer colour list; "Meiˊñɪ-qeˊñu (“very much" |
| qeˊñu | ckt | proposed |  | white mixed with brown |  | Chukchee reindeer colour list; "“very much qeˊñu,”" |
| Kerg̣ɪˊpɪtku-qeˊñu | ckt | proposed |  | speckled with white |  | Chukchee reindeer colour list; "Kerg̣ɪˊpɪtku-qeˊñu (“speckled with white”" |
| Poˊñolɪn | ckt | proposed |  | Mushroom-Eater | a name given to a reindeer | name given "to a Chukchee reindeer"; "Poˊñolɪn), etc" |
| Qäyūˊ | ckt | proposed |  | fawn |  | Chukchee reindeer age terms; "Qäyūˊ (“fawn”)" |
| Qliˊkin | ckt | proposed |  | male fawn |  | Chukchee reindeer age terms; "Qliˊkin (“male fawn”)" |
| ečveˊk | ckt | proposed |  | female fawn |  | Chukchee reindeer age terms; "ečveˊk (“female fawn”)" |
| Pêˊêčvak | ckt | proposed |  | less than one year old | a reindeer age term, for both male and female | "Pêˊêčvak (both male and female)" |
| Peˊnvel | ckt | proposed |  | male … from one to two years old | a reindeer age term | "Peˊnvel (male)" |
| vañqaˊs˙-qor | ckt | proposed |  | female … from one to two years old | a reindeer age term | "vañqaˊs˙-qor (female)" |
| Krɪmɪˊntɪ | ckt | proposed |  | male … from two to three years old | a reindeer age term | "Krɪmɪˊntɪ (male)" |
| krɪˊm-qor | ckt | proposed |  | female … from two to three years old | a reindeer age term | "krɪˊm-qor (female)" |
| Taačɪmɪˊntɪ | ckt | proposed |  | male … from three to four years old | a reindeer age term | "Taačɪmɪˊntɪ (male)" |
| ñêraˊn-ɪg̣rɪˊm-qor | ckt | proposed |  | [literally, “two times krɪˊm-qor”] a female … from three to four years old | a reindeer age term | "ñêraˊn-ɪg̣rɪˊm-qor ([literally" |
| Ñireqäˊulɪn | ckt | proposed |  | “one of the second time” … male … from four to five years old | a reindeer age term | "Ñireqäˊulɪn ([“one of the second time”]" |
| tur-rewkuteˊtɪlɪn | ckt | proposed |  | “new doe grown” … female … from four to five years old | a reindeer age term | "tur-rewkuteˊtɪlɪn ([“new doe grown”]" |
| Ñĭroqaˊulɪn | ckt | proposed |  | one of the third time … male … from five to six years old | a reindeer age term | "Ñĭroqaˊulɪn ([one of the third time”]" |
| reˊwkut | ckt | proposed |  | “doe” … female … from five to six years old | a reindeer age term | "reˊwkut ([“doe”] female)" |
| Ñĭraqaˊulɪn | ckt | proposed |  | one of the fourth time |  | Chukchee reindeer age terms; "Ñĭraqaˊulɪn (“one of the fourth time”)" |
| Čŭˊmñɪñ | ckt | proposed |  | buck |  | Chukchee reindeer age terms; "Čŭˊmñɪñ (“buck”)" |
| Lêˊê-wattaˊp | ckt | proposed |  | genuine moss, |  | Chukchee reindeer-moss names; "Lêˊê-wattaˊp (“genuine moss,”" |
| êˊlhu-wattaˊp | ckt | proposed |  | white moss |  | Chukchee reindeer-moss names; "êˊlhu-wattaˊp (“white moss”)" |
| koˊo-wattaˊp | ckt | proposed |  | large moss |  | Chukchee reindeer-moss names; "koˊo-wattaˊp (“large moss”)" |
| Qai-wattaˊpqai | ckt | proposed |  | small moss |  | Chukchee reindeer-moss names; "Qai-wattaˊpqai (“small moss”)" |
| êˊmu-wattaˊp | ckt | proposed |  | fine moss |  | Chukchee reindeer-moss names; "êˊmu-wattaˊp (“fine moss”)" |
| kɪˊmčir | ckt | proposed |  |  | the black variety of Qai-wattaˊpqai (“small moss”), a reindeer-moss | "kɪˊmčir, black" |
| loˊᵋqai | ckt | proposed |  |  | the light-green variety of Qai-wattaˊpqai (“small moss”), a reindeer-moss | "loˊᵋqai, light green" |
| Kaimaˊ-wattaˊp | ckt | proposed |  | bald moss, |  | Chukchee reindeer-moss names; "Kaimaˊ-wattaˊp (“bald moss,”" |
| aᵋm-tal-wattaˊp | ckt | proposed |  | ground-bones moss |  | Chukchee reindeer-moss names; "aᵋm-tal-wattaˊp (“ground-" |
| Koihuˊ-wattaˊp | ckt | proposed |  | glacier moss |  | Chukchee reindeer-moss names; "Koihuˊ-wattaˊp (“glacier moss”)" |
| Mɪˊrg̣ɪčhɪn | ckt | proposed |  |  | a kind of reindeer-moss, found in two colors | "Mɪˊrg̣ɪčhɪn, also of two colors" |
| uwaˊla-mɪˊrg̣ɪčhɪn | ckt | proposed |  |  | the black variety of the reindeer-moss Mɪˊrg̣ɪčhɪn, like very rough tangled horse-hair | "uwaˊla-mɪˊrg̣ɪčhɪn, black" |
| êᵋw-mɪˊrg̣ɪčhɪn | ckt | proposed |  | wolf’s moss |  | Chukchee reindeer-moss names; "êᵋw-mɪˊrg̣ɪčhɪn (“wolf’s moss”)" |
| Kaˊkwêl-wattaˊp | ckt | proposed |  | ear-like moss, |  | Chukchee reindeer-moss names; "Kaˊkwêl-wattaˊp (“ear-like moss,”" |
| Aioˊpɪču-wattaˊp | ckt | proposed |  | pricking moss |  | Chukchee reindeer-moss names; "Aioˊpɪču-wattaˊp (“pricking moss”)" |
| koˊnên-vaˊᵋg̣lɪñɪn | ckt | proposed |  | horse-fodder |  | "as the Chukchee call it" |
| am-yaˊra-wuˊrra | ckt | proposed |  | the tents are visible one from the other |  | "in the Chukchee conception of the word" |
| yɪčhɪˊyɪkwɪn | ckt | proposed |  | lineage |  | "the lineage (yɪčhɪˊyɪkwɪn)" |
| Tɪñeiˊmɪt | ckt | proposed |  |  | a man’s name: a Chukchee reindeer-breeder who in 1872 brought his scabies-stricken herd to Nishne-Kolymsk to be slaughtered | "a Chukchee reindeer-breeder, Tɪñeiˊmɪt" |
| nɪm-tuˊmg̣ɪt | ckt | proposed |  | “camp-companions,” “camp-neighbors” |  | "The Chukchee language has no special term for assistants"; "called by the common word nɪm-tuˊmg̣ɪt" |
| vêloˊlhɪn | ckt | proposed |  | ear |  | Chukchee owner's ear-mark; "(vêloˊlhɪn, “ear”)" |
| čaˊat | ckt | proposed |  | lasso |  | "lasso (čaˊat)" |
| čɪˊkɪl | ckt | proposed |  | heavy wooden club | fastened to a rein or halter and jerked in breaking reindeer to driving-sledges | Chukchee reindeer-driving gear: "of the čɪˊkɪl"; chapter on reindeer-driving, book's own world |
| Yaˊg̣tač-vaˊɪrg̣ɪn | ckt | proposed |  | Life [giving] Being |  | Chukchee spirit in a Chukchee passage: "Yaˊg̣tač-vaˊɪrg̣ɪn (“Life [giving] Being”)" |
| kayuˊr | ru itl | proposed |  | driver | a dog-driving term: the driver of a dog-team | "used by the Russians in northeastern Siberia" and "are both of Kamchadal origin" |
| oˊshtol | ru itl | proposed |  | brake | a dog-driving term: the brake of a dog-sledge | "used by the Russians in northeastern Siberia" and "are both of Kamchadal origin" |
| keˊyux | itl | proposed |  | driver | a dog-driving term: the driver of a dog-team | "In Kamchadal the" driver is called keˊyux |
| oˊcxtlᴇnañ | itl | proposed |  | brake | the brake of a dog-sledge | "In Kamchadal the" ... "the brake, oˊcxtlᴇnañ" |
| t-ocxtaˊl-ɪck | itl | proposed |  | I work with a brake |  | Kamchadal verb: "from the verb t-ocxtaˊl-ɪck" |
| wuteˊl | ckt | proposed |  | brindle wolf |  | "The names of dogs among the Chukchee" |
| uweˊlᴇ | ckt | proposed |  | black |  | "The names of dogs among the Chukchee" |
| êˊlhar | ckt | proposed |  | white fox |  | "The names of dogs among the Chukchee" |
| keiˊñɪn | ckt | proposed |  | bear |  | dog names, "The names of dogs among the Chukchee" |
| veˊʟ̣ᴇ | ckt | proposed |  | raven |  | dog names, "The names of dogs among the Chukchee" |
| neneˊn | ckt | proposed |  | infant |  | dog names, "The names of dogs among the Chukchee" |
| titiˊñɪ | ckt | proposed |  | needle |  | dog names, "The names of dogs among the Chukchee" |
| pappaˊlhɪn | ckt | proposed |  |  | a dog’s name, given only to black dogs; it cannot be translated | "The names of dogs among the Chukchee": "pappaˊlhɪn, which is given only to black dogs" |
| eliˊhɪkɪ | ckt | proposed |  |  | a dog’s name that cannot be translated | "The names of dogs among the Chukchee" |
| Hē | mul | ratified |  | stopping-signal | a slow, drawling dog-driving call | a dog-driving call (1-147): translingual, the editor's ruling 2026-12-23 |
| Taraˊx | mul | ratified | taraˊx |  |  | a dog-driving call (1-147): translingual, the editor's ruling 2026-12-23 |
| taraˊx | mul | ratified |  | To the right! | a dog-driving call (Indighirka Russians and Yakut) | a dog-driving call (1-147): translingual, the editor's ruling 2026-12-23 |
| Taiñm | mul | ratified |  | To the left! | a dog-driving call (Indighirka Russians and Yakut) | a dog-driving call (1-147): translingual, the editor's ruling 2026-12-23 |
| taiñm | mul | ratified | Taiñm |  |  | a dog-driving call (1-147): translingual, the editor's ruling 2026-12-23 |
| Pošaˊ | mul | ratified |  | Go ahead! | a dog-driving call | a dog-driving call (1-147): translingual, the editor's ruling 2026-12-23 |
| S˙utaˊ | mul | ratified |  | To the right! … here | a dog-driving call, from the Russian s˙uda | a dog-driving call (1-147): translingual, the editor's ruling 2026-12-23 |
| s˙utaˊ | mul | ratified | S˙utaˊ |  |  | a dog-driving call (1-147): translingual, the editor's ruling 2026-12-23 |
| Poša | mul | ratified | Pošaˊ |  |  | a dog-driving call (1-147): translingual, the editor's ruling 2026-12-23 |
| pod˙ | mul | ratified |  | Go, go! | a dog-driving call of Russian origin | a dog-driving call (1-147): translingual, the editor's ruling 2026-12-23 |
| Pod˙ | mul | ratified | pod˙ |  |  | a dog-driving call (1-147): translingual, the editor's ruling 2026-12-23 |
| Huᵋy | mul | ratified |  | Go ahead! | a dog-driving call (Kamchadal and Koryak) | a dog-driving call (1-147): translingual, the editor's ruling 2026-12-23 |
| huᵋy | mul | ratified | Huᵋy |  |  | a dog-driving call (1-147): translingual, the editor's ruling 2026-12-23 |
| □ña | mul | ratified |  | Stop! | a dog-driving call (Kamchadal and Koryak), made by drawing the set lips tightly in and quickly opening the mouth | a dog-driving call (1-147): translingual, the editor's ruling 2026-12-23 |
| Čutaˊ | mul | ratified | S˙utaˊ |  |  | a dog-driving call (1-147): translingual, the editor's ruling 2026-12-23 |
| čutaˊ | mul | ratified | S˙utaˊ |  |  | a dog-driving call (1-147): translingual, the editor's ruling 2026-12-23 |
| Tɪ | mul | ratified |  | To the right! | a dog-driving call (Asiatic Eskimo) | a dog-driving call (1-147): translingual, the editor's ruling 2026-12-23 |
| tɪ | mul | ratified | Tɪ |  |  | a dog-driving call (1-147): translingual, the editor's ruling 2026-12-23 |
| Añ | mul | ratified |  | Go ahead! | a dog-driving call (Asiatic Eskimo), identical with an urging call of the Point Barrow Eskimo | a dog-driving call (1-147): translingual, the editor's ruling 2026-12-23 |
| añ | mul | ratified | Añ |  |  | a dog-driving call (1-147): translingual, the editor's ruling 2026-12-23 |
| Tuˊlla | mul | ratified |  | Go ahead! | a dog-driving call (Asiatic Eskimo), identical with an urging call of the Point Barrow Eskimo | a dog-driving call (1-147): translingual, the editor's ruling 2026-12-23 |
| tuˊlla | mul | ratified | Tuˊlla |  |  | a dog-driving call (1-147): translingual, the editor's ruling 2026-12-23 |
| s˙uda | ru | proposed |  |  |  | "S˙utaˊ (from s˙uda [сюда]) signifies “here.”" |
| mêˊmêl | ckt | proposed |  | ringed or rough seal |  | "Russian Siberian, акипка; Chukchee, mêˊmêl" |
| keliˊlɪn | ckt | proposed |  | the spotted one |  | "Chukchee, keliˊlɪn [“the spotted one”]" |
| veˊhɪl-keliˊlɪn | ckt | proposed |  | ribbon-seal |  | "Chukchee, veˊhɪl-keliˊlɪn" |
| uˊᵋnel | ckt | proposed |  | “ground-seal” or “thong-seal;” |  | "Chukchee, uˊᵋnel" |
| êˊlhɪ-waˊpak | ckt | proposed |  | white agaric |  | "Its name in Chukchee is waˊpak" and "The Chukchee believe" |
| veˊqän | ckt kpy | proposed |  | wachna | a fish; the name covers various species of Gadi | "Chukchee and Koryak, veˊqän" |
| qañaˊyolhin | ckt | proposed |  | sculpin | the name covers various species of Cotti | "Russian, быкъ рыба; Chukchee, qañaˊyolhin" |
| Amrakˊwurg̣ɪn | ckt | proposed | Amraˊwkurg̣ɪn |  |  | Chukchee hero, "Amrakˊwurg̣ɪn, already mentioned"; "In times of war a fight with lances" |
| rêˊsqᴀn-vaˊlᴇ | ckt | proposed |  | a cutlass |  | "rêˊsqᴀn-vaˊlᴇ, “a cutlass”" among "Maritime Chukchee" |
| lɪˊê-ran | ckt | proposed |  | genuine house |  | "The general type of the Chukchee habitation" ... "always called “genuine house” (lɪˊê-ran)" |
| yaraˊñɪ | ckt | proposed |  | tent |  | "HOUSE OF THE REINDEER CHUKCHEE. — The tent (yaraˊñɪ) of the Reindeer" |
| teˊwrɪril | ckt | proposed |  | set of three poles | the central poles of the tent, its foundation and among the sacred objects of the household | "this set of three poles" in the Reindeer Chukchee house section |
| vaˊrêt | ckt | proposed |  | short thin stakes | parts of the tent frame, joined in pairs or threes round the central poles | "Stakes of wood or of bone of the whale replace the vaˊrêt" in the Maritime Chukchee house |
| učviˊčɪt | ckt | proposed |  | cross-bars | of the tent frame | "They support cross-bars" of the Reindeer Chukchee tent |
| uˊttᴀmɪt | ckt | proposed |  | roof-poles | of the tent frame | "Long thin roof-poles (uˊttᴀmɪt)" of the Reindeer Chukchee tent |
| liˊi-yiˊliil | ckt | proposed |  | genuine language |  | "the Chukchee language is called liˊi-yiˊliil" |
| liˊi-nɪˊmnɪm | ckt | proposed |  | genuine habitation |  | "In the same way the Chukchee language is called" |
| liˊê-oraˊwêʟat | ckt | proposed |  | genuine men |  | "In the same way the Chukchee language is called"; "the people themselves, liˊê-oraˊwêʟat" |
| retteˊm | ckt | proposed |  | covering of the outer tent | also the smoked, curried leather got from it, used for boots, trousers and mittens | "The best curried leather of Chukchee make is the retteˊm" |
| yoroˊñɪ | ckt | proposed |  | inner room | the box-shaped sleeping-room inside the tent | "The inner room (yoroˊñɪ) has the shape" in the Reindeer Chukchee tent |
| eˊtti | ckt | proposed |  | thumbs |  | "These stakes are called" in the Chukchee tent's sleeping room |
| aig̣ɪˊs˙qa-ron | ckt | proposed |  | leeward room | the left side of the sleeping-room, facing northwest | "leeward room" in the Chukchee tent's sleeping room, "These names call to mind the" winds and compass |
| aiwaˊʟon | ckt | proposed |  | windward room |  | "windward room" in the Chukchee tent's sleeping room, "These names call to mind the" winds |
| kɪˊnmen | ckt | proposed |  | rear side | the back of the sleeping-room in the Chukchee tent | "The rear side (kɪˊnmen) of the sleeping-room" in the Chukchee tent |
| rôle | none | proposed |  |  |  | "plays the rôle of the protecting spirit": English word with French accent |
| leiˊhu-tuˊmg̣ɪn | ckt | proposed |  | travelling-companion |  | "which then plays the rôle of the protecting spirit" in the Chukchee winter house |
| tɪˊʟɪ-ran | ckt | proposed |  |  | the entrance-room, a part of the winter dwelling of the Reindeer Chukchee | "room (tɪˊʟɪ-ran) is formed of a few" parts of the Chukchee winter house |
| or-raˊn | ckt | proposed |  | wooden house |  | "An or-raˊn" is "a lodge made of poles" |
| yaˊñan | ckt | proposed |  | space in the tent behind the sleeping-room |  | "The Reindeer Chukchee have no particular storehouses or cellars" |
| waˊlkar | ckt | proposed |  | jaw-bone house | an underground house framed with jaw-bones, found in ruins in Chukchee and Eskimo villages | "The waˊlkar of the Maritime Chukchee and Asiatic Eskimo" |
| waˊlkarat | ckt | proposed |  | jaw-bone houses | the plural of waˊlkar; underground houses framed with jaw-bones | "(waˊlkar; pl., waˊlkarat)" in the Chukchee ruins passage |
| pag̣g̣oˊlhɪn | ckt | proposed |  | vane |  | "called pag̣g̣oˊlhɪn" in the Chukchee lamp passage |
| yanřaᵋ-laˊul | ckt | proposed |  | single man |  | "and is used also in some of the Koryak camps" shows the Chukchee kettle-pole is named so |
| rɪˊpeˊñɪ | ckt | proposed |  | stone maul | a tool of the bone-breaking set | "The stone maul (rɪˊpeˊñɪ) is oblong in shape" in the Chukchee bone-breaking set |
| mangaˊuda | xcv | proposed |  | stone maul |  | "a word which is supposed to belong to the old Chuvantzy language" |
| kiˊvlet | ckt | proposed |  | a kind of soup | made of blood mixed with fat, chopped guts and edible roots | "First of all is kiˊvlet, a kind of soup" among Chukchee foods |
| g̣aˊttɪ | ckt | proposed |  | iron adze |  | "the iron adze" (g̣aˊttɪ) in Chukchee woodwork, "to the Lamut and the Yukaghir" |
| luˊᵋmine | ckt | proposed |  | gouge |  | "The gouge (luˊᵋmine) is used chiefly" in Chukchee woodwork |
| rêˊččêt-vaˊlᴇ | ckt | proposed |  | belt-knife |  | "The knives used by the Chukchee differ chiefly in size" |
| peˊqul | ckt | proposed |  | butcher-knife | the semilunar knife used by women | "It is called among the" Chukchee "peˊqul" |
| ūˊlaq | ypk | proposed |  | butcher-knife | the semilunar knife used by women | "and among the Asiatic Eskimo" |
| ñaˊwan-wal | ckt | proposed |  | woman’s |  | "a word which resembles the name of the" Eskimo knife, so the Chukchee word |
| ñilhɪˊlhɪn | ckt | proposed |  | leather line |  | "Among the Reindeer Chukchee it is used" |
| mêmɪčêˊčhɪn | ckt | proposed |  | seal-skin leather |  | "The skill of the natives in cutting the skin" in Chukchee thongs passage |
| uᵋnečiˊčhɪn | ckt | proposed |  | ground-seal leather |  | "is best in quality" in Chukchee thongs passage |
| rɪrkaˊ-ñêˊlhɪn | ckt | proposed |  | walrus-line |  | "of the walrus-hide" in Chukchee thongs passage |
| g̣ɪˊrg̣ɪr | ckt | proposed |  | reindeer fire-tool | the wooden fire-board, roughly human in shape, used with the fire-drill and kept as a sacred object | "in Chukchee, g̣ɪˊrg̣ɪr, pl." |
| ñiˊläq | ckt | proposed |  | round wooden drill | part of the fire-making implement | "a round wooden drill (ñiˊläq)" in the Chukchee fire-making passage |
| ñɪrg̣ɪčɪčoˊčin | ckt | proposed |  | upper piece | the part of the fire-making implement that holds the top of the drill | "an upper piece (ñɪrg̣ɪčɪčoˊčin)" in the Chukchee fire-making passage |
| tɪñuˊčin | ckt | proposed |  | bow | the bow that turns the drill of the fire-making implement | "and a bow (tɪñuˊčin) separate from the drill" in the Chukchee fire-making passage |
| keˊwe-miˊlhɪmil | ckt | proposed |  | chafing |  | "Among the Maritime Chukchee, American matches" |
| Kereˊtkun | ckt | proposed |  |  | the sea-god of the Maritime Chukchee, one of the chief "Beings of the Sea" | "the sea-god Kereˊtkun and his wife" of the Maritime Chukchee; "The Reindeer people do not consider Kereˊtkun a Chukchee" |
| keˊrg̣ɪ-pčeˊkɪt | ckt | proposed |  | dry boots |  | "Chukchee have the so-called" |
| kaˊlhê-kêˊr | ckt | proposed |  | joint-suit |  | "and is called in Chukchee kaˊlhê-kêˊr" |
| maˊkɪ | ckt | proposed |  | square diaper | sewed on at the back of a child’s combination-suit | "A square / diaper (maˊkɪ)" in Chukchee children's clothing, whose Russian name "is taken from the Chukchee" |
| maˊka | ru | proposed |  | diaper with moss |  | "Its" "Russian name, мака (maˊka)" |
| ottaˊᵋ-laˊulqaitê | ckt | proposed |  | wooden manikins |  | "worn by an old man among the Reindeer" Chukchee |
| veˊlvɪ-yeˊhɪt | ckt | proposed |  | raven feet | the typical snowshoe of the Chukchee | "is the so-called “raven feet”" among the Chukchee snowshoes |
| ireˊlɪn | ckt | proposed |  | host of the race | the principal man of a camp at its reindeer-race, who supplies the prize | "who figures as the host of the race (ireˊlɪn)" |
| rɪˊpyo | ckt | proposed |  | the thing stuck in | the prize of a reindeer-race, tied to a branch stuck into the snow | "it is called “the thing stuck in” (rɪˊpyo)" at the Chukchee race |
| uˊlvɪlɪn | ckt | proposed |  | motionless |  | "women among the Chukchee have foot-races" of Athletic Sports; wrestling term; precedes only |
| viriˊtɪlɪn | ckt | proposed |  | the attacking one | in a wrestling-match, the one who tries to throw the other | "Several Chukchee tales describe a peculiar" wrestling; same passage on Chukchee sports |
| inetviˊrkɪn | ckt | proposed |  | becoming lighter of foot | the common expression for exercises of running and strength | "The Maritime Chukchee and Eskimo have foot-races" and "The common" expression for these exercises |
| pič-eiñeˊrkɪn | ckt | proposed |  | to call with the throat | making rhythmical guttural sounds in the dances of young girls | "Young girls have dances of their own" in the Chukchee chapter on songs and dances |
| Kowlaˊiñɪn | ckt | proposed |  |  | a word of the song of The-One-eyed-One dance, in the line translated "The-One-eyed-One called with his throat till his other eye got out (of the socket)" | "Each song, with the accompanying dance, has the name of the animal represented" |
| pičeˊiñei | ckt | proposed |  |  | a word of the song of The-One-eyed-One dance, in the line translated "The-One-eyed-One called with his throat till his other eye got out (of the socket)" | "The most frequently performed are the Raven and The-One-eyed-One" dances |
| rɪpeˊt | ckt | proposed |  |  | a word of the song of The-One-eyed-One dance, in the line translated "The-One-eyed-One called with his throat till his other eye got out (of the socket)" | "The song of The-One-eyed-One is accompanied by a few words" sung by the girls |
| Aˊnɪ | ckt | proposed |  |  | a word of the song of the dance "The Boneless One", in the line Aˊnɪ vai! aˊnɪ vai!, translated "I became boneless!" | "Its song has the following words" in the Chukchee songs and dances |
| aˊnɪ | ckt | proposed |  |  | a word of the song of the dance "The Boneless One", in the line Aˊnɪ vai! aˊnɪ vai!, translated "I became boneless!" | "Another is called “The Boneless One.”" among the dances of the Chukchee girls |
| mñê-g̣aˊʟᴇ | ckt | proposed |  | ceremonial bird | the fighting sandpiper (Totanus pugnax) | "The Chukchee call this bird “ceremonial bird” (mñê-g̣aˊʟᴇ)" |
| qeˊpel | ckt | proposed |  | “kick,” “kicked thing,” | the word used for a ball | "The word used for the ball (qeˊpel)" under "The Chukchee employ both hand-balls and foot-balls" |
| oˊkkal | ckt | proposed |  |  | a children’s game of catching small wooden hoops on a stick | "A game which is called oˊkkal" in the Chukchee children's games chapter |
| Zuñi | none | proposed |  |  |  | "The implements of the Mexican and Zuñi Indians" an English tribal name with ñ |
| yuˊᵋut | ckt | proposed |  |  | the game of making figures with loops of thread round the fingers, somewhat like cat’s-cradle | "In Asia it existed among the Chukchee from the Kolyma to the Pacific coast" and "The game is called yuˊᵋut" |
| Iˊlir | kpy | proposed |  | Култусно | a village of northern Kamchatka or the adjacent Pacific shore; the gloss is its Russian name | the editor's ruling, off the scan: in the column "Northern Kamchatka and Adjacent Pacific Shore", against Култусно; "Names of native villages and other localities are given in aboriginal form" |
| Hatɪˊykan | krk | proposed |  | Хатырка | the Kerek name of the river, the gloss being its Russian name | "Its Kerek name is / Hatɪˊykan or Hatɪˊrkan" |
| Hatɪˊrkan | krk | proposed |  | Хатырка | the Kerek name of the river, the gloss being its Russian name | "Its Kerek name is / Hatɪˊykan or Hatɪˊrkan"; the Chukchee variety is given as Vatɪˊrkan |
| teleˊnkin | ckt | proposed |  | old tidings |  | "as the Chukchee call everything relating to their mythology or history" |
| pɪˊñɪltê | ckt | proposed |  |  | the word for tidings in teleˊnkin pɪˊñɪltê, "old tidings" (mythology and history), and äqälileˊtkɪn pɪˊñɪltê, war tales | "as the Chukchee call everything relating to their mythology or history"; also "which is called äqälileˊtkɪn pɪˊñɪltê" in the Chukchee wars section |
| yuˊwa | ypk | proposed |  | its man | the spirit or "genius" supposed to live within an object | "(in Asiatic-Eskimo, yuˊwa)" |
| g̣êtɪˊnvɪlênat | ckt | proposed |  | having a master |  | "say that they are g̣êtɪˊnvɪlênat (“having a master”)" of the Chukchee animism |
| g̣equliˊlinet | ckt | proposed |  | having a voice |  | "but more often they call / them g̣equliˊlinet (“having a voice”)" in the Chukchee religion chapter |
| eñeˊñɪlɪnä | ckt | proposed |  |  | the first word of eñeˊñɪlɪnä loˊᵋo, translated "things seen by a shaman" | "In the cosmogonical statements of the Chukchee shamans (so-called / eñeˊñɪlɪnä loˊᵋo" |
| loˊᵋo | ckt | proposed |  | things seen by a shaman |  | "eñeˊñɪlɪnä loˊᵋo, “things seen by a shaman”" in Chukchee shamans' statements |
| bâton | none | proposed |  |  |  | "as a drum under the bâton" French word in English prose |
| g̣eˊmg̣e-kuliˊlɪn | ckt | proposed |  | everything has its own voice |  | "everything has its own voice / (g̣eˊmg̣e-kuliˊlɪn)" in a Chukchee statement of this character |
| g̣aˊmg̣a-êtɪˊnvɪlɪn | ckt | proposed |  | everything … its own master |  | "or its own master (g̣aˊmg̣a-êtɪˊnvɪlɪn)" in a Chukchee statement of this character |
| keˊlᴇ | ckt | proposed |  | evil spirit |  | "In the same way the Koryak kaˊla corresponds, / to the Chukchee keˊlᴇ" |
| yaˊnřa-vaˊrat | ckt | proposed |  | separate tribe | said of the intoxicating fly-agaric mushrooms | "a “separate tribe” (yaˊnřa-vaˊrat)" in Chukchee beliefs about the intoxicating mushrooms |
| uˊttɪ-reˊmkɪn | ckt | proposed |  | People of wood |  | "“People of wood” (uˊttɪ-reˊmkɪn) personify" in the Chukchee chapter; precedes only |
| g̣enɪˊmlinet | ckt | proposed |  | have a household of their own | said of foxes | "the Chukchee conception of a “master”" in the same section; foxes “have a household of their own” (g̣enɪˊmlinet) |
| Rɪruˊltet | ckt | proposed |  |  | a name in Chukchee myth: a slave whom a family of eagles stole from the earth | "One family of eagles has a slave called" in the Chukchee mythology of animals as men |
| Pičvuˊčin | ckt kpy | proposed |  | owner of game | a spirit, no larger than a finger, who owns wild reindeer and all land-game and sends herds to the hunters | "Pičvuˊčin is a special “owner” of wild reindeer" among the Chukchee; and "Pičvuˊčin is known to the Koryak under" the same name |
| g̣êtɪˊnvɪlên | ckt | proposed |  | having a master |  | "the Chukchee conception of a “master” coincides" |
| g̣equliˊlin | ckt | proposed |  | having a voice |  | "g̣equliˊlin (“having a voice”)" in the Chukchee chapter |
| pêˊrkat | ckt | proposed |  | bowlders | plural of pêrkaˊpêr; bowlders held to have once been living beings, turned to stone by the Creator | "Those bowlders are called / pêˊrkat (pl. of pêrkaˊpêr)" in Chukchee mythology |
| pêrkaˊpêr | ckt | proposed |  |  | the singular of pêˊrkat, the bowlders held to have once been living beings | "pêˊrkat (pl. of pêrkaˊpêr)" in Chukchee mythology |
| pêrkaᵋˊ-laˊul | ckt | proposed |  | bowlder-man |  | "(pêrkaᵋˊ-laˊul, “bowlder-man”)" in the same passage of Chukchee mythology |
| êtɪˊnvɪt | ckt | proposed |  | owners | plural of êˊtɪn; the spirit owners of forests, rivers, lakes and the like | "special “owners” (êtɪˊnvɪt, pl. of êˊtɪn)" and "called “masters of reindeer” (qaaˊkên êtɪˊnvɪt)" among the Chukchee |
| êˊtɪn | ckt | proposed |  | master |  | "Chukchee êtɪˊnvɪlɪn, an ad- / jective from êˊtɪn (“master”)" |
| aunraˊlɪt | ckt | proposed |  | masters | plural of aunraˊlɪn; another name for the spirit owners of forests, rivers and lakes | "who are also called / “masters” (aunraˊlɪt, pl. of aunraˊlɪn" |
| aunraˊlɪn | ckt | proposed |  | “chief [in the] house” … “one of the chief house;” | the master of a Reindeer Chukchee camp; also the singular of aunraˊlɪt, the spirit masters | "The master of the camp, who lives in the / chief house, is called aunraˊlɪn" of the Reindeer Chukchee camp |
| keˊlet | ckt | proposed |  | spirits | plural of keˊlᴇ; strictly the harmful spirits, though loosely used of all kinds | "The Chukchee often call all these “masters” simply “spirits” (keˊlet)" |
| hɪthaˊ-kal | ckt | proposed |  | lake-spirit |  | "the “lake-spirit” (hɪthaˊ-kal)" of a lake in Anadyr Bay, a Chukchee sketch; precedes only |
| aˊnqa-kal | ckt | proposed |  | “spirit” living in the sea |  | "a “spirit” living in the sea (aˊnqa-kal)" among Chukchee sketches of spirits |
| Pɪpᴇˊkɪlhᴀ-hekeˊñɪlɪn | ckt | proposed |  | Mouse-Driver | a cat’s-cradle figure of Chukchee children; also one of the reindeer-drivers of the constellation Lynx | "“Mouse-Driver” (Pɪpᴇˊkɪlhᴀ-hekeˊñɪlɪn) forms one of the favorite figures" of cat's-cradles among Chukchee children |
| epeˊpil | kpy ckt | proposed |  | “little father,” … “grandfather” … “priest.” | “grandfather” in Koryak territory, of cliffs seen as petrified ancestors; in the Chukchee trading-jargon, the Russian priest | "Even the word “epeˊpil” is rather Koryak than Chukchee"; "in Chukchee it belongs / to the trading-jargon" |
| apaˊpêl | kpy ckt | proposed | epeˊpil |  |  | "usually called “grandfather” (epeˊpil, apaˊpêl²)" in Koryak territory; footnote "Compare p. 19, Footnote 2" on vowel-harmony forms in Chukchee |
| Kuyqɪnn˙aˊqu | kpy | proposed |  | Big-Raven | the chief deity of the Koryak, often identified with the Creator | "Some of these names exist also among the Koryak"; "With them, / Tenantoˊmñɪ is also the Creator"; and in Koryak territory "mostly Big- / Raven (Kuyqɪnn˙aˊqu)" |
| Peruˊten | ckt | proposed |  | one … clad in walrus-gut | a name of the sea-god Kereˊtkun, and of a cliff on the middle Anadyr said to be him turned to stone | "one cliff on / the middle of the Anadyr River is called Peruˊten" |
| Epeˊpil | ckt kpy | proposed | epeˊpil |  |  | "In Koryak it signifies" and "in Chukchee it belongs to the trading-jargon" |
| Taˊn˙ñɪn-wêˊthaw | ckt | proposed |  | words of Taˊn˙ñɪt | the Chukchee name for the alien, mostly Koryak, words in the Russo-Chukchee trading-jargon | "which the Chukchee call" |
| Kaˊmak | ckt kpy | ratified | kaˊmak |  |  | the editor's ruling, Koryak: "Kaˊmak means in Koryak" and "The word kaˊmak is used also in Chukchee"; ckt kpy, the editor's ruling 2026-12-23: Koryak, and "The word kaˊmak is used also in Chukchee for the “spirit of disease”" (The Chukchee, 2-038) |
| Kaitakaˊlhɪn | kpy | proposed |  | Brother |  | "four-fifths of them belong to the language of the Koryak" |
| Rɪhnaˊlhɪn | kpy | proposed |  | Wolf |  | "belong to the language of the Koryak" |
| Pañkaiˊpɪrkɪn | kpy | proposed |  | He marries by Christian rite … He puts on a hat (nuptial crown). | the first is the meaning in the Russo-Chukchee jargon, the second the meaning in Koryak | "Such words are, for instance" |
| vaɪrg̣êˊtɪ | ckt | proposed |  | To the vaˊɪrg̣ɪn | in the common people’s answer to whom a sacrifice is offered; meant of a being friendly to man | "no Chukchee will openly confess to having made" |
| kalag̣tɪˊ | ckt | proposed |  | to the keˊlᴇ | in the common people’s answer to whom a sacrifice is offered; meant there of a being friendly to man | "Both names were intended for the class of beings" |
| vaˊɪrg̣ɪt | ckt | proposed |  | “beings” … “benevolent spirits.” | plural of vaˊɪrg̣ɪn; supernatural beings, benevolent ones when nothing is added | "Some of the Chukchee say that ochre comes from the vaˊɪrg̣ɪt" |
| aqaˊm-vaˊɪrg̣ɪt | ckt | proposed |  | bad beings; |  | "For example, aqaˊm-vaˊɪrg̣ɪt indicates" |
| pag̣čêˊm-vaˊɪrg̣ɪt | ckt | proposed |  | meddling beings; | a name for the evil spirits, chiefly those of mysterious nervous diseases | "The last name is given chiefly to the" |
| g̣ɪtteˊpɪčɪt | ckt | proposed |  | the clever ones | a Chukchee name for all classes of supernatural beings | "also called by the / Chukchee" |
| Iˊlla | kpy | ratified |  |  | a man in a Koryak tale cited from Jochelson, who brings home a stone-hammer wife | "Thus, the stone hammers in Tale No. 48"; kpy, the editor's ruling 2026-12-25: a character of Jochelson's Koryak Tale No. 48 (2-017) |
| versâ | la | proposed |  |  |  | Latin: “vice versâ” |
| Kɪluˊ | kpy | proposed |  | a niece of Big-Raven |  | "Other instances given by Mr. Jochelson refer to the transformation" |
| Etɪˊnvaḷaᵋn | kpy | proposed |  |  | the Koryak counterpart of the Chukchee êtɪˊnvɪlɪn, of the “owners” of places and animals | "Etɪˊnvaḷaᵋn corresponds to the Chukchee êtɪˊnvɪlɪn" |
| êtɪˊnvɪlɪn | ckt | proposed |  |  | an adjective from êˊtɪn (“master”) | "corresponds to the Chukchee êtɪˊnvɪlɪn" |
| kaˊla | kpy | proposed |  |  | the Koryak spirit, corresponding to the Chukchee keˊlᴇ | "In the same way the Koryak kaˊla corresponds" |
| KEˊLET | ckt | proposed | keˊlet |  |  | "Within the limits of the Chukchee land, keˊlet live" |
| liˊi-keˊlet | ckt | proposed |  | genuine spirits | the first class of spirits, invisible evil ones bringing disease and death | "occupied by the Chukchee tribe" |
| teiˊn˙ñɪčɪt | ckt | proposed |  | murderers | a name for the first class of spirits, the evil ones bringing disease and death | "always fight against the Chukchee warriors" |
| Tirk-eˊrmin | ckt | proposed |  | Sun Chief | the Chukchee name for the Russian Emperor | "latter name the Chukchee, in common with many other tribes of Siberia" |
| nuˊtenut | ckt | proposed |  |  | the word in Tirk-eˊrmin nuˊtenut, the “country belonging to the Sun Chief” | "By this / latter name the Chukchee" |
| Keˊlet | ckt | proposed | keˊlet |  |  | "Keˊlet belong to the wilderness" |
| notaˊs˙qa-kaˊlat | ckt | proposed |  | ground-spirits | the spirits who live in desert places | "the Chukchee are extremely afraid to travel" |
| notaˊs˙qa-vaˊɪrg̣ɪt | ckt | proposed |  | ground-beings | the spirits who live in desert places | "protect themselves against / the keˊlet with various devices" |
| Iuˊmetun | ckt | proposed |  |  | the most dreaded of the spirits of desert places, who causes a nervous disease of the same name | "On some Chukchee / pencil-sketches, Iuˊmetun" |
| Liliˊlhɪk | ckt | proposed |  | Hanging-Eyes | a “ground-spirit” with eyes hanging down on thin threads | "the other “ground-spirits” are" |
| Qon-lêˊlo | ckt | proposed |  | One-Eyed | a “ground-spirit” with only one eye | "have no special names; but the Chukchee" |
| aˊlvam-vaˊlɪt | ckt | proposed |  | of different sort | said of the faces of the “ground-spirits”, unlike anything else on earth | "agree that they are numerous" |
| Keˊlᴇ | ckt | proposed | keˊlᴇ |  |  | "says a proverb" |
| pontaˊɪrɪnkên | ckt | proposed |  | is fond of liver | in a proverb, said of the spirit keˊlᴇ | "is fond of liver" |
| reˊkkeñɪt | ckt | proposed |  | spirits | plural of reˊkkeñ; the usual name of these spirits on the Pacific side | "The Chukchee sacrifice to the reˊkkeñɪt" |
| reˊkkeñ | ckt | proposed |  | “spirits” … monster with a bear’s body and very large ears | a spirit on the Pacific side; in the Kolyma country, the monster | "The name reˊkkeñ is borrowed by the Eskimo from the Chukchee" |
| aᵋtw-eˊrmečɪn | ckt | proposed |  | boat-master |  | "the reˊkkeñɪt and of their reindeer and dogs" |
| aˊlvam-vaˊlɪn | ckt | proposed |  | of different form | said of the outward appearance of spirits, and of the unusual animals sacrificed to them | "The outward appearance of the reˊkkeñɪt" |
| Teˊg̣g̣i | ckt | proposed |  | cough-spirit |  | "The keˊlet of several diseases have special names" |
| Piˊti | ckt | proposed |  | rheum-spirit |  | "have special names, and are / described in detail" |
| Eˊtel | ckt xcv | ratified |  | “Syphilis-spirits” … Chuvantzy | the name both of small red disease spirits and of the Chuvantzy people; also given as a protective personal name | "Among them are the names of"; as eˊtel: the Chuvantzy's self-name and a Chukchee stem, two languages (the editor, 2026-12-23) |
| Ehreˊer | ckt | proposed |  | colic-spirit |  | "The “colic-spirit” (Ehreˊer or" |
| Eˊhrɪp | ckt | proposed |  | colic-spirit |  | "the drawings of the Chukchee" |
| loˊlg̣ɪlɪt | ckt | proposed |  |  | a race of giants who do not harm men | "The Chukchee also believe in the existence of a race of giants" |
| Kopaˊlha-hêˊlhêlɪn | ckt | proposed |  | One-with-a-Walrus-Blubber-Skin | a giant, shown in a native sketch | "One of the sketches mentioned (Fig. 211)" |
| yaˊnřa-kaˊlat | ckt | proposed |  | “separate spirits” … “assistant spirits” | the shamans’ “spirits”, which come at their call | "The shamans produce these" |
| yaˊnřa-koˊlêt | ckt | proposed |  | separate vioces | another name for the shamans’ “spirits”, whose voices seem to come from different directions | "voices seem to come from different directions" |
| eñeˊñɪt | ckt | proposed |  |  | a name for the “spirits” that come at the call of the shamans | "Another name for these" |
| Eˊñeñ | ckt | proposed |  | Christian God | also applied to the crucifix and images of saints; in lower case, to all kinds of medicines | "The Christian God is called Eˊñeñ" |
| iwčuˊwg̣i | ckt | proposed |  | the long one |  | "the Chukchee" spirits' self-names; passage on keˊlet naming themselves: "calls itself “the long one” (iwčuˊwg̣i)" |
| wakɵˊtva-taˊ-iočg̣ɪn | ckt | proposed |  | [home] sitting bag |  | Chukchee "spirits" name in Religious Ideas: "“[home] sitting bag” (wakɵˊtva-taˊ-iočg̣ɪn)" |
| Aˊñɪka | ckt | proposed |  |  | a man’s name: an old shaman living in the village of Nuˊnlig̣ren | "One old shaman, Aˊñɪka by name" |
| t-ɪt-vaˊrkɪn | ckt | proposed |  | “I exist,” “I am” |  | Chukchee verb-form of vaˊɪrg̣ɪt: "This word in the verb- / form is t-ɪt-vaˊrkɪn" |
| taaroˊnyo | ckt | proposed |  | benevolent spirits sacrificed to |  | Chukchee sacrifice spirits: "“benevolent spirits sacrificed to” (taaroˊnyo / vaˊɪrg̣ɪt)" |
| taaroˊñg̣ɪrg̣ɪt | ckt | proposed |  | [directions] sacrificed to |  | "The Chukchee distinguish twenty- / two “directions”" and "“[directions] sacrificed to” (taaroˊñg̣ɪrg̣ɪt)" |
| kanoˊɪrg̣ɪn | ckt | proposed |  | being a crown |  | Chukchee zenith direction: "“being a / crown” (kanoˊɪrg̣ɪn)" |
| g̣ɪnoˊn-kanoˊn | ckt | proposed |  | middle crown |  | Chukchee zenith direction: "“middle crown” (g̣ɪnoˊn-kanoˊn)" |
| g̣ɪnoˊn-vaˊɪrg̣ɪn | ckt | proposed |  | middle being |  | Chukchee zenith direction: "“middle being” / (g̣ɪnoˊn-vaˊɪrg̣ɪn)" |
| Tñaˊɪrg̣ɪn | ckt | proposed |  | Morning-Dawn |  | "Tñaˊɪrg̣ɪn (“Morning- / Dawn”) of the Chukchee becomes Tñahɪˊtñɪn in Koryak" |
| Mratñaˊɪrg̣ɪn | ckt | proposed |  | Right-hand Dawn |  | shamans' division of the Chukchee Dawn: "“Right-hand Dawn” (Mratñaˊɪrg̣ɪn)" |
| Lɪˊê-tñaˊɪrg̣ɪn | ckt | proposed |  | Genuine Dawn |  | Chukchee Dawn division: "“Genuine Dawn” (Lɪˊê-tñaˊɪrg̣ɪn)" |
| Ñaˊchɪ-tñaˊɪrg̣ɪn | ckt | proposed |  | Left-hand Dawn |  | Chukchee Dawn division: "“Left-hand Dawn” (Ñaˊchɪ-tñaˊɪrg̣ɪn)" |
| Wuˊs˙quus˙ | ckt | proposed |  | Darkness | also the name under which the “directions” of the evening are classed together | "Darkness (Wuˊs˙quus˙)" in a passage on what "the Chukchee say" |
| Tñe-čeiˊvuñe | ckt | proposed |  | Dawn-walking-Woman |  | "Dawn-walking-Woman (Tñe-čeiˊvuñe)" in the Chukchee Dawn passage |
| Tñeˊs˙qᴀ-ñe | ckt | proposed |  | Dawn-Top-Woman |  | "Dawn-Top-Woman (Tñeˊs˙qᴀ-ñe)" in the Chukchee Dawn passage |
| ᴇˊrrɪ | ckt | proposed |  |  | a word of the phrase saying that the Dawn and the Twilight are “wife companions”, that is, have a wife in common | "The Chukchee say the Dawn and the Twilight are “wife / companions” (Tñaˊɪrg̣ɪn ᴇˊrrɪ g̣iˊthilɪn g̣eñewtuˊmg̣ä)" |
| g̣iˊthilɪn | ckt | proposed |  |  | a word of the phrase saying that the Dawn and the Twilight are “wife companions”, that is, have a wife in common | "The Chukchee say the Dawn and the Twilight are “wife / companions” (Tñaˊɪrg̣ɪn ᴇˊrrɪ g̣iˊthilɪn g̣eñewtuˊmg̣ä)" |
| g̣eñewtuˊmg̣ä | ckt | proposed |  | wife companions |  | "The Chukchee say the Dawn and the Twilight are “wife / companions” (Tñaˊɪrg̣ɪn ᴇˊrrɪ g̣iˊthilɪn g̣eñewtuˊmg̣ä)" |
| Notaˊs˙qa-vaˊɪrg̣ɪn | ckt | proposed |  | nadir … “earth-being,” | one of the “directions” of the compass; a sacrifice to it is sometimes meant for the earth | Chukchee "directions": "Notaˊs˙qa-vaˊɪrg̣ɪn signifies literally “earth-being,”" |
| äviˊrɪ-nuˊtenut | ckt | proposed |  | peltry-bearing country |  | "(äviˊrɪ-nuˊtenut), at the place where the sky / touches the earth" |
| Kavraˊ-ñña | ckt | proposed |  | Walking-around-Woman |  | Chukchee Sun's wife: "Walking- / around-Woman (Kavraˊ-ñña)" |
| Koˊrg̣ɪ-ña | ckt | proposed |  | Rejoicing-Woman |  | Chukchee Sun's wife: "Rejoicing-Woman (Koˊrg̣ɪ-ña)" |
| Uˊnpɪñe | ckt | proposed |  | Stuck-Staff-Woman |  | Chukchee spirit in the Sun passage: "Stuck-Staff-Woman / (Uˊnpɪñe)" |
| Attɪˊg̣ɪtkɪ | ckt | proposed |  |  | a man’s name: a shaman in a Chukchee tale who visits other worlds and carries off the daughter of the Earth | "In one tale a shaman named Attɪˊg̣ɪtkɪ went with his cousin to the sea" |
| Nuˊtenut | ckt | proposed |  | Earth | in a Chukchee tale, the owner of a world, whose daughter has Sun, Moon and others as suitors | "The owner of that world is the Earth (Nuˊtenut)" |
| Iluˊkälin-eˊñer | ckt | proposed |  | motionless star |  | "which is called in the / Chukchee language Iluˊkälin-eˊñer" |
| Iluˊk-eˊñer | ckt | proposed |  | motionless star |  | "called in the / Chukchee language Iluˊkälin-eˊñer or Iluˊk-eˊñer" |
| Unp-eˊñer | ckt | proposed |  | the pole-stuck star |  | "called in the / Chukchee language Iluˊkälin-eˊñer or Iluˊk-eˊñer", "or Unp-eˊñer (“the pole-stuck star”)" |
| Leˊutti | ckt | proposed |  | Heads | the stars Arcturus and Vega | "“Heads” (Leˊutti)" among Chukchee star names; Eskimo: "names of constellations, and stars among the Aiˊwan Eskimo are almost all literal translations from the Chukchee" |
| Yanoʟaˊut | ckt | proposed |  | Front Head |  | Chukchee star name: "“Front Head” (Yanoʟaˊut)" |
| Yaaʟaˊut | ckt | proposed |  | Rear Head |  | Chukchee star name: "“Rear Head” (Yaaʟaˊut)" |
| Pehiˊttin | ckt | proposed |  | Eagle | a constellation made of the stars Altair and Tarared, believed to be a forefather of the tribe | "combined / by the Chukchee into a separate constellation, and are called Pehiˊttin"; Koryak "Pehiˊttin is called Paˊhɪttɪn" is its variant |
| Rulteˊnnin | ckt | proposed |  | Orion |  | "Orion, which is called Rulteˊnnin"; Koryak forms given separately |
| Tin-wuˊrrɪn | ckt | proposed |  | similar to ice |  | "Tin-wuˊrrɪn (“similar to ice”). The Chukchee use the same word" |
| tiˊntin | ckt | proposed |  | ice |  | "The Chukchee use the same word (tiˊntin) for “ice” and “glass.”" |
| Vêˊtča-ñeˊut | ckt | proposed |  | standing-woman |  | Chukchee star name: "Leo is called Vêˊtča-ñeˊut (“standing-woman”)" |
| Ñaus˙qaǰoˊmkɪn | ckt | proposed |  | group of women |  | among the Chukchee star names: "The Pleiades are called Ñaus˙qaǰoˊmkɪn (“group of women”)" |
| Čêˊʟo-maˊᵋqɪm | ckt | proposed |  | copper arrow |  | Chukchee star name: "called Čêˊʟo-maˊᵋqɪm (“copper arrow”)" |
| čŭmña-nleteˊtɪlɪn | ckt | proposed |  | buck-carriers |  | Chukchee star name: "are called čŭmña-nleteˊtɪlɪn (“buck-carriers”)" |
| wɪyotkɪñaˊulɪt | ckt | proposed |  | sling-throwers |  | Chukchee star name: "“sling-throwers” (wɪyotkɪñaˊulɪt)" |
| Čig̣eiˊ-veˊem | ckt | proposed |  | Pebbly River |  | Chukchee name of the Milky Way: "Pebbly / River (Čig̣eiˊ-veˊem)"; Koryak variant given as "Čehaiˊ-vaˊyam" |
| g̣uˊpkᴀ-velerkileˊlɪt | ckt | proposed |  | elk-hunters |  | Chukchee constellation name: "“elk-hunters” (g̣uˊpkᴀ-velerkileˊlɪt)" |
| miluteˊmkɪn | ckt | proposed |  | group of hares |  | Nordquist's Chukchee star name restored: "differ from mine only in the method of transcription" and "must be read miluteˊmkɪn (“group of hares”)" |
| veñkeˊnřu | ckt | proposed |  | reindeer-dam |  | Chukchee star name: "“reindeer-dam” (veñkeˊnřu)" |
| kaˊḷa | kpy | proposed |  |  | a Koryak name for keˊlet, spirits, of all kinds | "In Koryak, keˊlet of all kinds are called kaˊla, kaˊḷa, kaˊḷak" |
| kaˊḷak | kpy | proposed |  |  | a Koryak name for keˊlet, spirits, of all kinds | "In Koryak, keˊlet of all kinds are called kaˊla, kaˊḷa, kaˊḷak" |
| kaˊmak | ckt kpy | ratified |  | “evil spirit,” … “spirit of disease,” | in Russo-Chukchee jargon also “death” or “dying” | the editor's ruling, Koryak: Koryak: "In Koryak, keˊlet of all kinds are called"; also Chukchee: "The word kaˊmak is used also in Chukchee"; and "the word “kaˊmak” is Koryak, and is rarely / used by the Chukchee"; ckt kpy, the editor's ruling 2026-12-23: Koryak, and "The word kaˊmak is used also in Chukchee for the “spirit of disease”" (The Chukchee, 2-038) |
| ñiˊnvit | kpy | proposed |  |  | a Koryak name for keˊlet, spirits, of all kinds | "In Koryak, keˊlet of all kinds are called kaˊla, kaˊḷa, kaˊḷak, kaˊmak, also ñiˊnvit" |
| toṛnɪṛak | ypk | proposed |  | keˊlᴇ | the Asiatic Eskimo name for this kind of spirit | "The Asiatic Eskimo call the keˊlᴇ toṛnɪṛak (pl. toṛnɪṛat)" |
| toṛnɪṛat | ypk | proposed |  | keˊlᴇ | the plural of toṛnɪṛak | "The Asiatic Eskimo call the keˊlᴇ toṛnɪṛak (pl. toṛnɪṛat)" |
| toṛnak | ipk | proposed |  |  | the American Eskimo word from the same root as the Asiatic Eskimo toṛnɪṛak, a spirit | "toṛnak of the American Eskimo" |
| miraˊxpak | ypk | proposed |  | second class of keˊlet | the Asiatic Eskimo name of these spirits, evidently an augmentative | "called by the Asiatic / Eskimo miraˊxpak" |
| miraˊxpahit | ypk | proposed |  | second class of keˊlet | the plural of miraˊxpak: they live on the seashore and leave enormous footprints | "The miraˊxpahit live somewhere on the seashore" after "called by the Asiatic / Eskimo miraˊxpak" |
| raˊkka | ypk | proposed |  |  | the Eskimo form of the Chukchee reˊkkeñ, a name borrowed from them for a kind of spirit | "borrowed by the Eskimo from the Chukchee, and becomes raˊkka" |
| vahɪˊyñɪn | kpy | proposed |  | being | the northwestern Koryak form of the Chukchee vaˊɪrg̣ɪn | "vahɪˊyñɪn in the northwestern dialect of the Koryak" |
| kɪyaˊṛnaṛak | ypk | proposed |  | being | derived from a verb meaning “I exist”, “I am” | "In Eskimo it is called kɪyaˊṛnaṛak" |
| kɪyaṛ-na-kuˊña | ypk | proposed |  | I exist |  | "derived from the verb kɪyaṛ-na-kuˊña" of the Eskimo name |
| Tñahɪˊtñɪn | kpy | proposed |  | Morning-Dawn | the Koryak form of the Chukchee Tñaˊɪrg̣ɪn | "becomes Tñahɪˊtñɪn in Koryak" |
| Pilaˊxčuč | itl | proposed |  |  | the Kamchadal name of Pičvuˊčin, a special “owner” of wild reindeer and of all land-game | "to the Kamchadal under the name of Pilaˊxčuč" |
| aᵋlkaˊp-añaˊi | kpy | proposed |  | nailed star | a name of the Polar Star | "In Koryak several of the stars have names similar to those in Chukchee" |
| aᵋčkaˊp-añaˊi | kpy | proposed | aᵋlkaˊp-añaˊi |  |  | "according to Mr. Jochelson,⁴ aᵋčkaˊp-añaˊi" in the Koryak star-names paragraph |
| Ruḷteˊyet | kpy | proposed |  | celestial archer | a name of the constellation Orion in some dialects | "the dialects of the eastern Koryak substitute r for y" |
| Ruḷteˊyelɪn | kpy | proposed |  |  | a name of the constellation Orion in some dialects | "in various dialects Ruḷteˊyet, Ruḷteˊyelɪn" |
| Yultaˊyat | kpy | proposed |  |  | a name of the constellation Orion in some dialects | "Ruḷteˊyelɪn, Yultaˊyat" among Koryak dialect names; "The dialect of Paren substitutes t for r" |
| Woḷvaˊkɪ-r-imtiˊlɪn | kpy | proposed |  | Crosswise-bow-carrier |  | "Yultaˊyat, or Woḷvaˊkɪ-r-imtiˊlɪn" in the Koryak dialects list |
| Ulveiyinitilaᵋn | kpy | proposed |  | Crosswise-bow-carrier | Mr. Jochelson’s name for the constellation Orion | "Mr. Jochelson has Ulveiyinitilaᵋn" and the footnote on his Koryak notes |
| Cɪcɪˊlo-xmä | kpy | proposed |  | Copper-arrow-head |  | "Aldebaran is called Cɪcɪˊlo-xmä" among the Koryak star names, "repeated in several dialects" |
| Paˊhɪttɪn | kpy | proposed |  |  | the name of the constellation Pehiˊttin (the stars Altair and Tarared) | "Pehiˊttin is called Paˊhɪttɪn" in the Koryak dialect names |
| Peˊgeten | kpy | proposed |  | suspended breath |  | "According to Mr. Jochelson, Peˊgeten" whose notes are Koryak |
| Kĭluˊ-ênaˊnvenañ | kpy | proposed |  | scraper of Kĭluˊ |  | "Orion’s Belt is called Kĭluˊ-ênaˊnvenañ" in the Koryak star-names paragraph |
| Kĭluˊ | kpy | proposed |  | niece of Big-Raven | a mythical personage, after whom Orion’s Belt and Corona Borealis are named | "Kĭluˊ being the name of a mythical" personage in the Koryak star-names paragraph |
| Kĭluˊ-plaˊkɪlhɪn | kpy | proposed |  | boot of Kĭluˊ |  | "Corona Borealis is called Kĭluˊ-plaˊkɪlhɪn" in the Koryak star-names paragraph |
| Ñawɪsqaˊtɪmkɪn | kpy | proposed |  | group of women |  | "name Ñawɪsqaˊtɪmkɪn" in the Koryak star-names paragraph |
| Čehaiˊ-vaˊyam | kpy | proposed |  | Pebbly River | a name of the Milky Way | "The dialect of Kamenskoye substitutes" "a for e (Čehaiˊ-vaˊyam)" |
| Yaᵋ-veˊyem | kpy | proposed |  | Clay River | a name of the Milky Way | "or Clay River (Yaᵋ-veˊyem)" in the Koryak star-names paragraph |
| ɪlvaˊ-kyɪ | kpy | proposed |  | wild reindeer-buck | a name of the constellation Ursa Major | "is ɪlvaˊ-kyɪ (“wild reindeer-buck;”" with "according to Mr. Jochelson, elweˊkyeñ" in the Koryak paragraph |
| elweˊkyeñ | kpy | proposed | ɪlvaˊ-kyɪ |  |  | "according to Mr. Jochelson, elweˊkyeñ" whose notes are Koryak |
| Käˊtmäč | kpy | proposed |  |  | a name of the Pleiades in most localities | "the Pleiades are called Käˊtmäč" with Paren and Kamenskoye Koryak dialects |
| Keˊrmɪs | kpy | proposed |  | little sieve |  | "Pleiades are called Käˊtmäč, Keˊrmɪs" in the Koryak paragraph |
| Naˊs˙kut | ypk | proposed |  | Heads | the name of a constellation, the one the Chukchee call Leˊutti | "among the Aiˊwan Eskimo are almost all literal translations" and "are called Naˊs˙kut" |
| Aṛnaṛayeˊɪt | ypk | proposed |  | group of women | the Pleiades | "among the Aiˊwan Eskimo are almost all literal translations"; "the Pleiades are called / Aṛnaṛayeˊɪt" |
| Hɪtoˊ-ʟap | ckt | proposed |  | large star | the planet Venus | "The Chukchee name of Venus, therefore" |
| Lêlaˊpɪčan | kpy | proposed |  | star |  | "the Koryak word Lêlaˊpɪčan" |
| lêlaˊpekin | kpy | proposed |  | to look on |  | "derived from the verb lêlaˊpekin" of the Koryak word |
| mŭk-äviˊrɪnleᵋn | ckt | proposed |  | with many clothes |  | "The Chukchee say that Venus is mŭk-äviˊrɪnleᵋn" |
| T-ênan-tɵmg̣ɪñ | ckt | proposed |  | Creator |  | "The first name is used chiefly in cosmogonical tales" among the Chukchee "Beings" |
| G̣ɪrg̣oˊl-vaˊɪrg̣ɪn | ckt | proposed |  | Upper Being |  | "corresponds to the “Upper Being” of the Chukchee" |
| Ñaˊrg̣ɪnên | ckt | proposed |  | “World,” literally, “the outer one” |  | "the third, in prayers and incantations" among the Chukchee "Beings" |
| Yaiˊvač-vaˊɪrg̣ɪn | ckt | proposed |  | Merciful Being |  | "The Chukchee, however, point out that the Creator" among the "Beings" |
| Yag̣taˊč-vaˊɪrg̣ɪn | ckt | proposed |  | Life-giving Being |  | "All of these “Beings” are powerful" among the Chukchee |
| Kɪntaˊ-vaˊɪrg̣ɪn | ckt | proposed |  | Luck-giving Being |  | "All of these “Beings” are powerful" among the Chukchee |
| tɵmg̣aˊ-arkɪn | ckt | proposed |  | “to arise,” “to spring to life” |  | "from the verb tɵmg̣aˊ-arkɪn" of the Chukchee Creator name |
| T-ênan | ckt | proposed |  |  | two prefixes, as in T-ênan-tɵmg̣ɪñ, the “Creator” | "T-ênan are two prefixes" of the Chukchee Creator name |
| t-ênan-aᵋqalêˊññɪñ | ckt | proposed |  | a bugbear |  | "In the same way, for instance, t-ênan-aᵋqalêˊññɪñ" continuing the Chukchee Creator note |
| äᵋqäliñeˊerkɪn | ckt | proposed |  | to be frightened |  | "from the verb äᵋqäliñeˊerkɪn" in the Chukchee prefix footnote |
| Qoˊrên | ckt | proposed |  |  | the first word of Qoˊrên vaˊɪrg̣ɪn, the “Reindeer Being”, who looks after the welfare of the herds | "The Reindeer people mention also the “Reindeer Being”" |
| Tenantoˊmñɪ | ckt | proposed |  | Creator |  | the editor's ruling: the Chukchee form — Jochelson's Koryak has Tenantoˊmwan; "Some of these names exist also among the Koryak" |
| Keˊtmet | kpy | proposed |  |  | a name of the Pleiades in Mr. Jochelson’s notes; the form of the Paren dialect, with t for r | "The dialect of Paren substitutes t for r (Keˊtmet)" |
| woḷvaˊkɪ-r-imtiˊlɪn | kpy | proposed |  | Crosswise-bow-carrier | a name of the star Rulteˊnnin | "the dialects of the eastern Koryak substitute r for y" |
| Vaˊɪrg̣ɪ-mataˊlɪ-raˊmkɪn | ckt | proposed |  | to the deities-allied-by-wife-people |  | the editor's ruling: "he married among the Reindeer Chukchee, who, on this ground, are called Vaˊɪrg̣ɪ-mataˊlɪ-raˊmkɪn", on the stem the book gives as "vaˊɪrg̣ɪn of the Chukchee" |
| G̣ɪčhoˊlkên | kpy | proposed |  | Upper One |  | "Some of these names exist also among the Koryak"; "corresponds to the “Upper Being” of the Chukchee" |
| G̣ɪčhol-etɪˊnvɪlan | kpy | proposed |  | Upper Master |  | "names analogous to those of the Koryak"; "corresponds to the “Upper Being” of the Chukchee" |
| Aˊñqa-vaˊɪrg̣ɪt | ckt | proposed |  | Beings of the Sea |  | "known only to the Maritime Chukchee" |
| Quyqɪnn˙aˊqu | kpy | proposed |  | Big-Raven | another pronunciation of Kuyqɪnn˙aˊqu, heard in the village of Kamenskoye | "Even there it is also pronounced Quyqɪnn˙aˊqu" of the Koryak Big-Raven Kuyqɪnn˙aˊqu, village of Kamenskoye |
| Čiñeiˊ-ñew | ckt | proposed |  |  | a name sometimes given to the wife of Kereˊtkun, the chief of the “Beings of the Sea” | "The chief “Beings of the Sea” are Kereˊtkun and his wife, who is sometimes called Čiñeiˊ-ñew" |
| Kaˊcak | ypk | proposed |  |  | the Asiatic Eskimo name of the sea deity Kereˊtkun | "By them, Kereˊtkun is called Kaˊcak" after "Some of the Asiatic Eskimo also bring sacrifices" |
| Nuliˊṛahak | ypk | proposed |  | big woman |  | "The Eskimo of Indian Point sacrifice also to the old woman"; "She is called Nuliˊṛahak" |
| yaˊra-vaˊɪrg̣ɪt | ckt | proposed |  | House-beings |  | "According to the Chukchee, this is because everything" |
| Olvaˊɪrg̣ɪn | ckt | proposed |  | motionless |  | "a shaman of the country of Anadyr told me" |
| Wuˊlve-ñeˊut | ckt | proposed |  | motionless woman |  | "Another man, of the Kolyma country, called his “house-spirit”" |
| vɪˊyolɪt | ckt | proposed |  | assistants | the helping spirits of the “Beings” | "Some of the “Beings” have so-called “assistants” (vɪˊyolɪt)" in a chapter on Chukchee beliefs |
| vɪˊyolɪn | ckt | proposed |  | assistant |  | "Other synonymes of the word puˊrel are"; "would be called vɪˊyolɪn"; Chukchee amulets |
| Tɪwlɪlkuˊt | ckt | proposed |  |  | a man’s name: a Chukchee of the Anadyr, owner of an image of a helping “spirit” | "belonging to Tɪwlɪlkuˊt, a Chukchee of the Anadyr" |
| Teˊg̣ret | ckt | proposed |  | the descen- ding one |  | "his name was Teˊg̣ret"; Chukchee system of winds |
| qêraˊlhɪn | ckt | proposed |  | west wind … southwest wind | the chief wind: the west wind in the Kolyma country, the southwest wind on the Chukchee Peninsula | "corresponding to the Chukchee qêraˊlhɪn" |
| añqaiˊhɪt | ckt | proposed |  | sea-winds |  | "the sea-winds (añqaiˊhɪt) which on the Arctic Sea come from the north" |
| qaačhêˊhɪn | ckt | proposed |  |  | a wind that comes along the seashore: from the northeast near the mouth of the Kolyma, from west-southwest near Indian Point | "The wind qaačhêˊhɪn, which, near the mouth of Kolyma River"; Chukchee winds |
| Vaˊikenan | kpy | proposed |  |  | a Koryak village on Penshina Bay | "in the village of Vaˊikenan, on Penshina Bay" with "The Koryak names of winds" |
| qeyaˊlhɪn | kpy | proposed |  | southwest | the name of a wind | "The Koryak names of winds as diagrammed for me"; "corresponding to the Chukchee qêraˊlhɪn" |
| empeiˊkɪn | kpy | proposed |  | northeast |  | "The Koryak names of winds as diagrammed for me" |
| yamwaˊihɪn | ckt | proposed |  | northeast | the name of a wind in the Kolyma country | "probably corresponding to yamwaˊihɪn of the Kolyma, which refers to the same wind" |
| hɪshoˊlan | kpy | proposed |  | up-[stream wind] |  | "Other winds among the Koryak of that village are hɪshoˊlan" |
| eˊwtelan | kpy | proposed |  | down-[stream wind] |  | "Other winds among the Koryak of that village are" |
| onm-eˊwtelan | kpy | proposed |  | inner down- |  | "Other winds among the Koryak of that village are" |
| ᵉɪᵋñɪpčiˊkɪt | ckt | proposed |  | long-nosed birds |  | "hunt the Chukchee reindeer herds"; "They are called ᵉɪᵋñɪpčiˊkɪt" |
| an˙ñaˊarkɪn | ckt | proposed |  | to be submerged |  | "trances of shamans, etc."; Chukchee shamanism |
| Kočaˊtko | ckt | proposed |  |  | a giant polar bear of Chukchee belief, with a body of solid ivory | "the Chukchee idea of the great polar bear Kočaˊtko" |
| Mɪrg̣-uˊmkɪ | ckt | proposed |  | bald polar bear | a fierce man-eating bear of Chukchee belief | "Mɪrg̣-uˊmkɪ (literally, “bald polar bear”)" among the Chukchee monsters after Kočaˊtko |
| Torgaˊnřa | eve | proposed |  |  | the ancestor of the Lamut, whose elder brother the northern Lamut say the bear is | "the northern Lamut say that the bear is the elder brother of Torgaˊnřa" |
| G̣ɪnoˊn-g̣aˊʟᴇ | ckt | proposed |  | middle [sea] bird | a “giant bird” of the open sea in Chukchee belief | "Another “giant bird” is “middle [sea] bird” (G̣ɪnoˊn-g̣aˊʟᴇ)" among the Chukchee monsters |
| Tuiˊketui | ckt | proposed |  | pike … “giant fish” | a pike on the Pacific shore; in the Kolyma country a man-eating fish of inland lakes | "On the Pacific shore, Tuiˊketui signifies a pike" |
| Yuˊutku-nnēˊn | ckt | proposed |  | biting fish | the pike, in the Kolyma country | "Pike, in the Kolyma country, is called “biting fish” (Yuˊutku-nnēˊn)"; Kolyma Chukchee |
| Kañaˊolhɪn | ckt | proposed |  | sculpin | also the name of a “giant fish” of Chukchee incantations | "Chukchee incantations mention another “giant fish,” called Kañaˊolhɪn" |
| Kañaˊyolhɪn | ckt | proposed |  |  | the “giant fish” of Chukchee incantations, which lies motionless in the middle of the sea | "Chukchee incantations mention another “giant fish”"; "the giant Kañaˊyolhɪn has existed" |
| Vaˊamên | ckt | proposed |  | kind of triton | a fabulous water animal, said to appear only to a man who will die soon | "Vaˊamên is a kind of triton"; "The Chukchee say that it appears only to a man who will die" |
| ᴇˊnmɪ-taˊañ | ckt | proposed |  | mountain echo | a being that lives among the mountains, with a body of stone | "The “mountain echo” (ᴇˊnmɪ-taˊañ) lives in the open"; Chukchee monsters |
| ɵˊttɪ-taˊañ | ckt | proposed |  | echo of the wood | a being of the poplar-forest, with a wooden body | "The “echo of the wood” (ɵˊttɪ-taˊañ) lives in the poplar-forest" |
| Täˊqɪ-ñeˊut | ckt | proposed |  | shining black woman |  | "called in Chukchee Täˊqɪ-ñeˊut" |
| Kuˊrg̣u-ñeˊut | ckt | proposed |  | Spider-Woman |  | "The Spider-Woman (Kuˊrg̣u-ñeˊut) descended from heaven" in Chukchee tales and incantations |
| Hälfte | de | proposed |  |  | a word in the title of a German book by L. Schrenck, Die Völker des Amur Landes, Zweite Hälfte | "Die Völker des Amur Landes, Zweite Hälfte" |
| Tñaˊɪrg̣ɪ-raˊmkɪn | ckt | proposed |  | Dawn-People | the inhabitants of the upper world | "or “Dawn-People” (Tñaˊɪrg̣ɪ-raˊmkɪn)"; Chukchee cosmogony |
| Iuˊtɪr-reˊmkɪn | ckt | proposed |  | Lower People | men, as the inhabitants of the upper world call them | "men are called “Lower People” (Iuˊtɪr-reˊmkɪn)" by the Upper People of Chukchee tales |
| Yêᵋ-pkêt-taˊg̣ɪn | ckt | proposed |  | Attainable Border of the Sky | a border of the horizon, where the sky is supposed to touch the earth | "Each border of the horizon is called “Attainable Border of the Sky” (Yêᵋ-pkêt-taˊg̣ɪn)" |
| G̣aˊlha-pkêt-taˊg̣ɪn | ckt | proposed |  | Attainable Border of the Birds | the gates of rock at the edge of the sky, which birds pass every fall | "“Attainable Border of the Birds” (G̣aˊlha-pkêt-taˊg̣ɪn)" |
| eñeˊneñe | ckt kpy | proposed |  | southeast | the name of a wind; the Chukchee call it and qêraˊlhɪn husband and wife | "qêraˊlhɪn and eñeˊneñe are husband and wife" (Chukchee); "identical with those of the Pacific-coast Chukchee" Koryak names of Vaˊikenan |
| uviˊrit | ckt | proposed |  | soul |  | "The soul is called uviˊrit" in the Chukchee Religious Ideas chapter; "The Chukchee call a man" |
| uvêˊkkɪrg̣ɪn | ckt | proposed |  | soul |  | "or more rarely uvêˊkkɪrg̣ɪn" for the soul, Chukchee religion |
| uviˊk | ckt | proposed |  | body |  | "the same root, uviˊk (“body”)" of the Chukchee soul words |
| Uvêˊ-kkɪrg̣ɪn | ckt | proposed |  | belonging to the body | a possible meaning of the word for the soul, uvêˊkkɪrg̣ɪn | "Uvêˊ-kkɪrg̣ɪn may" "mean “belonging to the body.”" |
| Tetkeˊyuñ | ckt | proposed |  | vital force of a living being |  | "Tetkeˊyuñ means the “vital force of a living" being; Chukchee soul passage |
| uviriˊtkɪlin | ckt | proposed |  | short of souls | said of a man whose nose is easily frost-bitten | "The Chukchee call a man whose" nose is easily frost-bitten "short of souls" (uviriˊtkɪlin) |
| Rɪˊntew | ckt | proposed |  |  | a man’s name: the young shaman of the tale of “The Scabby Shaman” | hero of "The Scabby Shaman" tale in a book on the Chukchee; "the young shaman" |
| liˊi-viˊᵋlɪt | ckt | proposed |  | genuine dead | those who died an ordinary death | "the “genuine dead” (liˊi-viˊᵋlɪt)" in Chukchee Regions of the Deceased |
| keˊle-viˊᵋlɪt | ckt | proposed |  | [through] keˊlᴇ dead | the dead who abide in the second band of the Aurora Borealis | "dead” (keˊle-viˊᵋlɪt)" in Chukchee Regions of the Deceased |
| ilhɪˊpɪlɪt | ckt | proposed |  | strangled ones | the dead who live in the third band of the Aurora Borealis | "the “strangled ones” (ilhɪˊpɪlɪt)" Chukchee regions of the deceased |
| moʟɪˊyñɪt | ckt | proposed |  | bloody ones | the dead who were killed with sharp weapons | "the “bloody ones” (moʟɪˊyñɪt)" Chukchee regions of the deceased |
| Aˊdka | kpy | proposed |  |  | a little river in Kamchatka, in a story from Krasheninnikoff | Krasheninnikov's story of "a member of a Maritime Koryak tribe" who "lived in the village Uka" and found a stone by "the little river Aˊdka" |
| ewyaˊnwɪčō | kpy | proposed |  | fixed by an incantation | what the Koryak call their amulets | "The Chukchee" amulets called "“fixed by an incantation” (ewyaˊnwɪčō)"; kpy by the editor's test of 2026-12-25 (the page does not say the Chukchee use it): "The Koryak give expression to this idea" |
| ok-kaˊmakɪt | ckt | proposed |  | wooden spirit | the plural of ok-kaˊmak: small, roughly shaped human images of wood, amulets | "Those made of wood are called ok-kaˊ- / mak (pl. ok-kaˊmakɪt)" among Chukchee amulets |
| luˊᵋlqälti | ckt | proposed |  | faces | the Chukchee name of amulets carved of wood or ivory, mostly a head or a face | "Some amulets are carved by the Chukchee" "“faces” / (luˊᵋlqälti)" |
| g̣ɪnrɪreˊtɪlɪn | ckt | proposed |  | watch-keeper | a common Chukchee name for all guardian amulets | "The common Chukchee / name for all these charms is “watch-keeper”" |
| inend˙uˊlɪn | ckt | proposed |  | guardian | a common Chukchee name for all guardian amulets | "The common Chukchee / name for all these charms" "“guardian” (inend˙uˊlɪn)" |
| vinreˊtɪlɪn | ckt | proposed |  | “helper” … “assistant” | a name for guardian amulets; also of a man who gives some special help | "The common Chukchee / name for all these charms" "“helper” (vinreˊtɪlɪn)" |
| vinreˊt-tuˊmg̣ɪn | ckt | proposed |  | “assisting companion” … “assistant” | a name for guardian amulets; also of a man who gives some special help | "“assisting com- / panion” (vinreˊt-tuˊmg̣ɪn)" under "The common Chukchee / name" for charms |
| leiˊg̣ukin | ckt | proposed |  | that used in travel | a name for guardian amulets, whose protection is especially desired when travelling | "“that used in travel” (leiˊg̣ukin)" Chukchee guardians |
| leiˊg̣u-tuˊmg̣ɪn | ckt | proposed |  | travelling companion | a name for guardian amulets, whose protection is especially desired when travelling | "“travelling companion” (leiˊg̣u-tuˊmg̣ɪn)" Chukchee guardians, "those of the Koryak" being only compared |
| kamaˊg̣rɪtɪn | ckt | proposed |  | “kaˊmak’s tooth” … “mammoth’s tusk,” “mammoth ivory.” |  | "In genuine Chuk- / chee also, kamaˊg̣rɪtɪn" |
| Ok-kaˊmak | ckt kpy | ratified | ok-kaˊmak |  |  | the editor's ruling, Koryak: "Ok-kaˊmak with the / Koryak is the name of a large wooden pole" and the Chukchee "ok-kaˊ- / mak" amulet; ckt kpy, the editor's ruling 2026-12-23: Koryak, and "The word kaˊmak is used also in Chukchee for the “spirit of disease”" (The Chukchee, 2-038) |
| kiˊpur | ckt | proposed |  |  | rude guardian figures of curried leather, fastened to clothing, the knife-scabbard or the walls of the sleeping-room | "They are called kiˊpur or kêproˊlhɪn" among Chukchee guardian amulets |
| kêproˊlhɪn | ckt | proposed |  |  | rude guardian figures of curried leather, fastened to clothing, the knife-scabbard or the walls of the sleeping-room | "kiˊpur or kêproˊlhɪn" among Chukchee guardian amulets |
| mñiˊkin | ckt | proposed |  |  | the first word of mñiˊkin uwäˊquč, “ceremonial husband,” a human image regarded as its owner’s supernatural husband | "“cere- / monial husband” (mñiˊkin uwäˊquč)" Chukchee amulets |
| uwäˊquč | ckt | proposed |  |  | the second word of mñiˊkin uwäˊquč, “ceremonial husband,” a human image regarded as its owner’s supernatural husband | "“cere- / monial husband” (mñiˊkin uwäˊquč)" Chukchee amulets |
| mñiˊqin | ckt | proposed |  |  | the first word of mñiˊqin ñeˊwän, “ceremonial wife,” a human image regarded as its owner’s supernatural wife | "“ceremonial wife” (mñiˊqin ñeˊwän)" Chukchee amulets |
| ñeˊwän | ckt | proposed |  |  | the second word of mñiˊqin ñeˊwän, “ceremonial wife,” a human image regarded as its owner’s supernatural wife | "“ceremonial wife” (mñiˊqin ñeˊwän)" Chukchee amulets |
| g̣eluˊᵋlqᴀʟ̣in | ckt | proposed |  | having a face | said of snow-beaters with a face carved on the handle as a protector | "“having a face” (g̣eluˊᵋlqᴀʟ̣in), Fig. 243" Chukchee snow-beaters |
| mɪng̣-aˊččaw | ckt | proposed |  | hand-wrapper | a leather strip with a bead, tied round an infant’s wrist and worn for life as a charm | "“hand-wrapper” (mɪng̣-aˊččaw)" Chukchee bead amulets |
| ronm-aˊččaw | ckt | proposed |  | arm-wrappers | bands worn tied around the arms, especially by women | "“arm-wrappers” (ronm-aˊččaw)" Chukchee bead amulets |
| čeˊwčeččew | ckt | proposed |  | head-wrapper | a head-band with a few beads, which has protective power | "“head-wrapper” (čeˊwčeččew)" Chukchee bead amulets |
| qlaˊulqaitê | ckt | proposed |  | manikins | the tiny bits of wood that in the Kolyma country replace the beads on protective head-bands | "“manikins” (qlaˊulqaitê)" Chukchee bead amulets |
| ᴇnnaˊn-yɪˊnlɪt | ckt | proposed |  | those having the same fire | related people who use fire from a common source | "“those having the same fire” (ᴇnnaˊn-yɪˊnlɪt)" Family Charms of the Reindeer Chukchee |
| kɪrñeˊ-tuˊmg̣ɪ-ret | ckt | proposed |  | old buck-fellow community | a term for kinship in the male line | "“old buck-fellow community”" (kɪrñeˊ-tuˊmg̣ɪ-ret) Family Charms of the Reindeer Chukchee |
| taiˊñɪkut | ckt | proposed |  | misfortune-protectors |  | "family charms (taiˊñɪkut)" of the Reindeer Chukchee |
| g̣iˊrg̣itti | ckt | proposed |  | reindeer fire-tool | plural of g̣ɪˊrg̣ɪr; the sacred wooden fire-board roughly shaped into a human form | "in Chukchee, g̣ɪˊrg̣ɪr, pl., / g̣iˊrg̣itti" |
| g̣ɪˊčg̣ɪč | kpy | proposed |  | reindeer fire-tool | the sacred wooden fire-board roughly shaped into a human form | "in Koryak, g̣ɪˊčg̣ɪč" |
| qaˊa-mêˊlhɪmêl | ckt | proposed |  | reindeer fire-tool | the sacred wooden fire-board roughly shaped into a human form | the editor's ruling: "This image is called “reindeer fire-tool”" among the family charms of the Reindeer Chukchee, on the book's Chukchee "qaˊa-raˊmkɪt (“Reindeer tribe.”)"; the Koryak form is given apart |
| eˊun | ckt | proposed |  |  | the first word of eˊun miˊlhɪlɪn, “one with the principal fire-tool,” the principal heir | "“one with the principal fire-tool” (eˊun miˊlhɪlɪn)" Reindeer Chukchee family charms |
| miˊlhɪlɪn | ckt | proposed |  | one with the fire-tool | the principal heir, who receives the oldest fire-board | "“one with the fire-tool” (miˊlhɪlɪn)" Reindeer Chukchee family charms |
| melhaˊᵋ-laˊul | ckt | proposed |  | fire-tool man | said of a new fire-board, in the master’s declaration “I have brought a fire-tool man” | "“I have / brought a fire-tool man” (melhaˊᵋ-laˊul)" Reindeer Chukchee family charms |
| taiˊñɪkulhɪn | ckt | proposed |  |  | singular, rarely used, of taiˊñɪkut, the family charms tied on strings, literally “misfortune-protectors” | "(sing., taiˊñɪkulhɪn, which, however, is rarely / used)" |
| qaaˊkên | ckt | proposed |  |  | the first word of qaaˊkên êtɪˊnvɪt, “masters of reindeer,” the wooden images on a family charm-string | "“masters of reindeer” (qaaˊkên êtɪˊnvɪt)" Reindeer Chukchee charm-strings |
| uˊttɪ-ñew | ckt | proposed |  | wooden woman | an image on the family charm-strings | "the “wooden woman” (uˊttɪ-ñew)" on Reindeer Chukchee charm-strings |
| ñew-eˊrmečɪn | ckt | proposed |  | mistress | the “wooden woman” image on the family charm-strings | "also called “mistress” (ñew-eˊrmečɪn)" on charm-strings |
| ottaˊᵋ-laˊul | ckt | proposed |  | wooden man | a figure on the family charm-strings, regarded as the husband of the “wooden woman” | "“wooden man” (ottaˊᵋ-laˊul or ott- / oraˊwêʟ̣an)" on charm-strings |
| uˊttɪ-leˊut | ckt | proposed |  | wooden head | the “wooden man” of a charm-string when it is only a head | "“wooden head” / (uˊttɪ-leˊut)" on charm-strings |
| kama-taˊhin | ckt | proposed |  | spirit-border |  | "in imitation of the most common of the Chukchee names" |
| kama-ñaˊut | ckt | proposed |  | spirit-woman |  | "in imitation of the most common of the Chukchee names" |
| ᴇnaˊattê | ckt | proposed |  | parts of the funeral clothes | plural of ᴇnaˊal; taken from grown members of the family and added to the family string of charms | "maritime mode of life predominated in ancient times with the whole Chukchee tribe" (Chukchee charm-strings); "ᴇnaˊattê (pl. of ᴇnaˊal)" |
| ᴇnaˊal | ckt | proposed |  |  | singular of ᴇnaˊattê, parts of the funeral clothes added to the family string of charms | "ᴇnaˊattê (pl. of ᴇnaˊal) are parts of the funeral clothes" in a Chukchee charm-string passage |
| veˊlvɪ-leˊut | ckt | proposed |  | raven’s head |  | "A raven’s head (veˊlvɪ-leˊut) is used" among the Chukchee charm-strings |
| ᵉiᵋh-leˊut | ckt | proposed |  | wolf’s head |  | "wolf’s head (ᵉiᵋh-leˊut) is used only as a" wooden image on the Chukchee charm-strings |
| teˊntin | ckt | proposed |  | walking-ground |  | "the men of the charm- strings walk (teˊntin" in the Chukchee drum passage |
| eˊun-miˊlhɪlɪn | ckt | proposed |  | “the one with the principal fire-tool” … “principal heir” |  | "the one with the principal fire-tool” (eˊun-miˊlhɪlɪn)" in the Reindeer Chukchee family-charms passage; "principal heir” (eˊun-miˊlhɪlɪn)" in Chukchee family law |
| qoˊrên | ckt | proposed | Qoˊrên |  |  | "spirit protecting rein- deer-breeding (qoˊrên vaˊɪrg̣ɪn)" in the Chukchee painting with blood |
| yorêˊlhɪn | ckt | proposed |  |  | a string of charms of a Maritime Chukchee family boat, connected with sea-mammal hunting | "This string of charms is called yorêˊlhɪn" among the Maritime Chukchee |
| rɪnɪluˊᵋ | ckt | proposed |  | hairy face | masks of reindeer-skin among the Maritime Chukchee, used by mothers to frighten children | "Maritime Chukchee, a couple of masks made of reindeer-skin" "called “hairy face” (rɪnɪluˊᵋ), after the manner of the Koryak" (the Koryak have their own word, "wooden face") |
| taaroˊng̣ɪrg̣ɪt | ckt | proposed |  | sacrifices | the Reindeer Chukchee ceremonials connected with the reindeer-herd | "differentiate those that are connected with the reindeer- herd from all others, and call them" sacrifices (taaroˊng̣ɪrg̣ɪt) in the Reindeer Chukchee ceremonials |
| lɪˊê-taaroˊng̣ɪrg̣ɪt | ckt | proposed |  | genuine sacrifices | the Reindeer Chukchee ceremonials connected with the reindeer-herd | "“genuine sacrifices” (lɪˊê-taaroˊng̣ɪrg̣ɪt)" in the Reindeer Chukchee ceremonials |
| poyaˊačên | ckt | proposed |  |  | the place for sacrifice, before the tent entrance or close behind the tent | "This place is called poyaˊačên" in the Reindeer Chukchee ceremonials |
| qaanmaˊtɪrg̣ɪn | ckt | proposed |  | reindeer slaughterings | the two fall sacrifices of the Reindeer Chukchee | "two “reindeer slaughterings” (qaanmaˊtɪrg̣ɪn)" in the Reindeer Chukchee fall slaughtering |
| wŭˊlha-qaanmaˊtɪrg̣ɪn | ckt | proposed |  | thin fawn-skin slaughtering | the first of the two fall sacrificial slaughterings | "thin fawn-skin slaughtering” (wŭˊlha-qaanmaˊtɪrg̣ɪn)" in the Reindeer Chukchee ceremonials |
| têêtawñɪˊɪrg̣ɪn | ckt | proposed |  | making skins for wearing [in the winter] | the second of the two fall sacrificial slaughterings | "for wearing [in the winter]” (têêtawñɪˊɪrg̣ɪn)" in the Reindeer Chukchee ceremonials |
| mêˊlhɪn | ckt | proposed |  | fireplace | a small mound of sod with a willow-twig on it, made in the fall slaughtering ceremonial | "called “fireplace” (mêˊlhɪn)" in the Reindeer Chukchee winter slaughtering |
| notaˊs˙qa-vaˊɪrg̣ɪn | ckt | proposed |  | nadir … “earth-being,” | a “direction” to which sacrifice is made, sometimes meant as a sacrifice to the earth | "one to the ground (notaˊs˙qa-vaˊɪrg̣ɪn)" in the Reindeer Chukchee winter slaughtering |
| kɪˊtkɪtɪk | ckt | proposed |  | first summer | a season of the Chukchee year | "the “first summer” (kɪˊtkɪtɪk)" under "Chukchee year" in the Reindeer Chukchee ceremonials |
| aˊnok | ckt | proposed |  | second summer | a season of the Chukchee year | "“second summer” (aˊnok)" under "Chukchee year" in the Reindeer Chukchee ceremonials |
| kiˊlvei | ckt | proposed |  | ceremonial of antlers |  | "ceremonial of antlers, which in Chukchee is called kiˊlvei"; also "called by the same name, Kiˊlvei" of the Maritime Chukchee |
| enankaaˊw-kurg̣ɪn | ckt | proposed |  | Sacrificing to the fire … “inducing the fire to crack;” |  | "Sacrificing to the fire (enankaaˊw-kurg̣ɪn," in the Reindeer Chukchee ceremonials |
| taˊg̣rɪ-tɪlaˊma | ckt | proposed |  | on the descending road | the journey from the winter pastures down to the summer locations | "(taˊg̣rɪ-tɪlaˊma, literally, “on the descending road;”" in the Reindeer Chukchee ceremonials |
| ênatčɪˊɪrg̣ɪn | ckt | proposed |  |  | a ceremonial: the Reindeer Chukchee one for wild reindeer-bucks killed in the herd; the Maritime Chukchee give the name to their walrus-hunting ceremonial | "With the Reindeer Chukchee the ceremonial has a special name, ênatčɪˊɪrg̣ɪn"; "called by the same name, ênatčɪˊɪrg̣ɪn" of the Maritime ceremonial |
| meˊñin | ckt | proposed |  | who [is there]? |  | "The master sings, “Ha, meˊñin?" in the Reindeer Chukchee ceremonial |
| leuˊton | ckt | proposed |  | a head [is there]! |  | "Ha, leuˊton!” (“Ha, who [is there]? Ha, a head [is there]!”)" sung in the Reindeer Chukchee ceremonial |
| mñêˊɪrg̣ɪn | ckt | proposed |  | thanksgiving ceremony |  | "a special thanksgiving ceremony (mñêˊɪrg̣ɪn)" in the Reindeer Chukchee ceremonials |
| têwlaˊɪrg̣ɪn | ckt | proposed |  | the shaking-off thin | a name for the dance at the thanksgiving ceremonial | "“the shaking-off thin” (têwlaˊɪrg̣ɪn)" in the Reindeer Chukchee thanksgiving ceremonial |
| mñiničuˊlɪt | ckt | proposed |  | ceremonial movers | the dancers on the outer side of the hearth, chiefly elderly men, at the thanksgiving ceremonial | "called “ceremonial movers” (mñiničuˊlɪt)" in the Reindeer Chukchee thanksgiving ceremonial |
| vêʟaˊlɪt | ckt | proposed |  | the standing ones | the women dancers on the inner side of the hearth at the thanksgiving ceremonial | "“the standing ones” (vêʟaˊlɪt)" in the Reindeer Chukchee thanksgiving ceremonial |
| vêˊʟa-ñeˊus˙qatti | ckt | proposed |  | the standing women | the women dancers on the inner side of the hearth at the thanksgiving ceremonial | "“the standing women” (vêˊʟa-ñeˊus˙qatti)" in the Reindeer Chukchee thanksgiving ceremonial |
| ineˊtiflɪn | ckt | proposed |  | that pinned to | an animal promised for sacrifice, with a bit of red cloth attached to one ear | "the animal is called “that pinned to” (ineˊtiflɪn)" among the Maritime Chukchee; "The same custom is observed among the Koryak" names a custom, not the word |
| Kiˊlvei | ckt | proposed | kiˊlvei |  |  | "ceremonial of antlers of the reindeer-breeders, which is called by the same name, Kiˊlvei" among the Maritime Chukchee |
| kaˊshim | ipk | proposed |  |  | the ceremonial house of the American Eskimo | "differs in many respects from the kaˊshim of the American Eskimo" |
| aᵋttoˊoralɪn | ckt | proposed |  | one with the front house | a name for the chief family of a camp | "“one with the front house” (aᵋttoˊoralɪn). This term is in full use among the reindeer-breeders" |
| Ooplaˊnto | ckt | proposed |  | Arisen-from-the-Garbage-Place |  | "at Mariinsky Post, the “front- house family” is that of Ooplaˊnto" among the Maritime Chukchee |
| lɪˊê-mñêˊɪrg̣ɪn | ckt | proposed |  | genuine thanksgiving ceremonial |  | "“genuine thanksgiving ceremonial” (lɪˊê-mñêˊɪrg̣ɪn)" in "The Chukchee have two different methods of celebrating this ceremonial" |
| poiˊhɪ-mñêˊɪrg̣ɪn | ckt | proposed |  | spear ceremonial |  | "“spear ceremonial” (poiˊhɪ-mñêˊɪrg̣ɪn)" in the Maritime Chukchee fall ceremonial |
| poiˊhɪ-ra-mñêˊɪrg̣ɪn | ckt | proposed |  | spear-house ceremonial |  | "“spear-house ceremonial” (poiˊhɪ-ra-mñêˊɪrg̣ɪn)" in the Maritime Chukchee fall ceremonial |
| poiˊhɪ-ran | ckt | proposed |  | spear house | the spear or pole stuck in the ground and stayed by lines, at the outdoor spear ceremonial | "called the “spear house” (poiˊhɪ-ran)" in the Maritime Chukchee fall ceremonial |
| naˊrgɪn-mñêˊɪrg̣ɪn | ckt | proposed |  | outdoor ceremonial |  | "The outdoor ceremonial (naˊrgɪn-mñêˊɪrg̣ɪn)" in the Maritime Chukchee fall ceremonial |
| aᵋmɪˊnpɪn | ckt | proposed |  | “bone [pole] stuck in” … “stuck-in poles” | a pole of whale-bone serving in some villages as a votive place | "the so-called “bone [pole] stuck in” (aᵋmɪˊnpɪn)" in the Maritime Chukchee village of Čeˊčin |
| piˊntᴇ | ckt | proposed |  | small fire | a ceremonial fire built on bare ground, figuring in all Chukchee ceremonials | "a small fire, which has a special name (“piˊntᴇ”)" in the Chukchee Kereˊtkun ceremonial; "figures in all the ceremonials of the Chukchee" |
| čukêˊɪrg̣ɪn | ckt | proposed |  | exchanging of presents |  | "“exchanging of presents” (čukêˊɪrg̣ɪn)" among the Maritime Chukchee |
| ñew-tuˊmg̣ɪt | ckt | proposed |  | “wife-companions” … “companions in wives” | the men joined in a group-marriage | "“companions in wives” (ñew-tuˊmg̣ɪt)" in "Marriage among the Reindeer Chukchee"; "among the Chukchee, frequently assume the bond of compound marriage" |
| Iˊwtun | ypk | proposed |  |  | a village of the Asiatic Eskimo | the editor's ruling, a Yupik name: "Among the Asiatic Eskimo the ceremonial of the winter" "in the villages Wuteˊen and Iˊwtun" |
| ireˊlɪt | ckt | proposed |  | “racers” or “masters of the race” | the family who arrange the ceremonial of tossing on the walrus-hide | the editor's ruling: "“racers” or “masters of the race” (ireˊlɪt)", unmarked where the book marks its Eskimo forms as "(Eskimo, …)" |
| aᵋm-ɪˊnpɪn | ckt | proposed | aᵋmɪˊnpɪn |  |  | "these Chukchee poles" resemble "the “stuck-in poles” (aᵋm-ɪˊnpɪn) of bone of whale" |
| ot-kaˊmak | ckt kpy | ratified | ok-kaˊmak |  |  | the editor's ruling, Koryak: "Among the Maritime Koryak, the “guardians of the village”" "called “wooden spirit” (ot-kaˊmak or ok-kaˊmak), the name applied in Chuk- chee to small wooden amulets"; ckt kpy, the editor's ruling 2026-12-23: Koryak, and "The word kaˊmak is used also in Chukchee for the “spirit of disease”" (The Chukchee, 2-038) |
| ok-kaˊmak | ckt kpy | ratified |  | wooden spirit |  | "Among the Maritime Koryak" ... "(ot-kaˊmak or / ok-kaˊmak)"; the Chukchee name for amulets is the bare word; ckt kpy, the editor's ruling 2026-12-23: Koryak, and "The word kaˊmak is used also in Chukchee for the “spirit of disease”" (The Chukchee, 2-038) |
| eñeˊñɪlɪt | ckt | proposed |  | those with spirits |  | "Individual shamans among the Chukchee / are called" "(eñeˊñɪlɪt" |
| eñeˊñɪtvɪlɪn | ckt | proposed |  | gathering inspiration | said of a young novice shaman | unmarked native form in the Chukchee shamanism chapter: "young man slowly “gathering inspiration” (eñeˊñɪtvɪlɪn)" |
| Teˊlpɪñä | ckt | proposed |  |  | a woman's name: a female shaman who told the author of her experiences | "A female shaman, by name Teˊlpɪñä", unmarked, in the Chukchee shamanism chapter |
| nɪkêˊraqên | ckt | proposed |  | very bright | said of the eyes of a shaman | unmarked native form in "the eyes of the shaman are very bright / (nɪkêˊraqên)" |
| nɪñɪˊrkɪlqin | ckt | proposed |  | he is bashful |  | "The Chukchee are well aware of the extreme nervousness of their shamans" "by the word nɪñɪˊrkɪlqin" |
| nɪrɪˊnᴀqên | ckt | proposed |  | fleeting | said of the shamanistic “spirits”, which flee before strange faces or voices | unmarked native form: "described as “fleeting” (nɪrɪˊnᴀqên)" |
| nuthiwiˊqin | ckt | proposed |  | soft to die | from a saying of the Chukchee about themselves, who quickly succumb to disease | "The Chukchee people are ‘soft to die’” (nuthiwiˊqin)" |
| Aˊmčê | ckt | proposed |  |  | a man's name: a rich reindeer-breeder and shaman of the western Kolyma country, in the small-pox epidemic of 1884 | tale "country of the western Kolyma", unmarked name of a "rich / reindeer-breeder" in the Chukchee shamanism chapter |
| eñeˊñɪtvu | ckt | proposed |  |  | part of the phrase eñeˊñɪtvu lɪˊnyo, “doomed to inspiration”, said of young persons called to be shamans | unmarked native phrase in the Chukchee chapter: "“doomed to inspiration” (eñeˊñɪtvu lɪˊnyo)" |
| lɪˊnyo | ckt | proposed |  |  | part of the phrase eñeˊñɪtvu lɪˊnyo, “doomed to inspiration”, said of young persons called to be shamans | unmarked native phrase in the Chukchee chapter: "“doomed to inspiration” (eñeˊñɪtvu lɪˊnyo)" |
| Teiˊñet | ckt | proposed |  |  | a man's name: a shaman in the country near the Wolverene River | "A shaman by the name of Teiˊñet, in the country near the Wolverene / River", unmarked |
| tur-eñeˊñɪtvɪllɪn | ckt | proposed |  | newly inspired | said of a young novice shaman | unmarked native form: "the “newly inspired” (tur-eñeˊñɪtvɪllɪn)" |
| Rɪkeˊwhi | ckt | proposed |  |  | a man's name: a Chukchee living at Mariinsky Post | "one Rɪkeˊwhi, a Chukchee living at Mariinsky Post" |
| tewitɪˊñɪrkɪn | ckt | proposed |  | he gathers shamanistic power |  | "“he gathers shamanistic power” (the verb / tewitɪˊñɪrkɪn" in the Chukchee chapter, unmarked |
| Kaˊtek | ypk | proposed |  |  | a man's name: a shaman from the village of Uñiˊsak at Indian Point, an acquaintance of the author's | "that of Kaˊtek from / the Aiwan Eskimo" |
| Kuwaˊkak | ypk | proposed |  |  | a boy's name: the elder son of Kaˊtek | son of Kaˊtek, in the story "from / the Aiwan Eskimo", at "Uñiˊsak at Indian Point" |
| Quikɪnn˙aˊqu | kpy | proposed |  |  | a man in a Koryak tale who makes himself a drum out of a louse and becomes a shaman | "In a Koryak tale, when Quikɪnn˙aˊqu unexpectedly makes for himself a / drum" |
| Yeˊtɪlɪn | ckt | proposed |  | The One Coming | a man's name referring to the return of the dead; borne by a shaman on the Dry Anui River | "Another man, Yeˊtɪlɪn by name, who belonged by birth to an Arctic / Maritime village" and "the Chukchee said laughingly" of him; also a Chukchee men's name in the names list |
| tetkeˊyuñ | ckt | proposed |  | “source of life” … vital force … heart’s life |  | unmarked native word in the Chukchee chapters: "“source of life” (tetkeˊyuñ)" |
| Telkäˊp | ckt | proposed |  |  | a tundra in the Chukchee country, home of the shaman Keleˊwg̣i | "A shaman from the Telkäˊp tundra", Chukchee country, unmarked |
| Keleˊwg̣i | ckt | proposed |  | Keˊlᴇ-man | a man's name taken from the spirits; borne by a shaman from the Telkäˊp tundra | "Some names are even those of spirits, — Keleˊwg̣i (keˊlᴇ-man)" in the Chukchee names; unmarked |
| Tɪluˊu | ckt | proposed |  |  | a man's name: a long-dead shaman, grandfather of the shaman Keleˊwg̣i | "He was a grandson of a great shaman, Tɪluˊu, long since deceased", Chukchee shaman, unmarked |
| G̣ɪyewteˊhɪn | ckt | proposed |  |  | a man's name: an acquaintance of the author's, a distant relative of the shaman Scratching-Woman | "by name G̣ɪyewteˊhɪn", an acquaintance of the Chukchee shaman at "Mariinsky Post", unmarked |
| tɪleˊᵋkeleˊlɪn | ckt | proposed |  | with an owl keˊlᴇ | said laughingly of a shaman with a nervous twitching in his face | "the Chukchee said laughingly" "“with an owl keˊlᴇ” (tɪleˊᵋkeleˊlɪn)" |
| Kɪˊmɪqäi | ckt | proposed |  |  | a man's name: a shaman of the Large Anui who wore woman's clothes | "by / name Kɪˊmɪqäi, whom I met on the Large Anui", unmarked |
| Koraˊwhê | ckt | proposed |  |  | a man's name: a shaman met in the Anui country | "the shaman Koraˊwhê, whom I met in the / Anui country", unmarked |
| kalatkoˊurg̣ɪn | ckt | proposed |  | communication with the spirits |  | unmarked native term: "“communication with the spirits” (kalatkoˊurg̣ɪn)" |
| hêtolaˊtɪrg̣ɪn | ckt | proposed |  | looking into | the second category of Chukchee shamanism, seeing the danger or good in store for people | "This branch of Chukchee shamanism" "“looking into” / (hêtolaˊtɪrg̣ɪn)" |
| G̣almuˊurg̣ɪn | ckt | proposed |  |  | a man's name: a soothsaying shaman met in the Anui country | "one shaman, by name G̣almuˊurg̣ɪn, whom I met in the / Anui country", unmarked |
| em-uviˊkɪlɪn | ckt | proposed |  | [with] only his [own] body |  | "The Chukchee said that he was" "(em-uviˊkɪlɪn)" |
| teñ-čɪˊmñulɪn | ckt | proposed |  | well-minded | said of shamans who ply their art to help the sufferers | "The / Chukchee have some idea of the difference between “well-minded” (teñ-čɪˊmñulɪn)" |
| kurg̣-eñeˊñɪlɪt | ckt | proposed |  | mocking shamans |  | "The / Chukchee have some idea" of "“mischievous” / (kurg̣-eñeˊñɪlɪt or kuˊñičh-eñeˊñɪlɪt" |
| kuˊñičh-eñeˊñɪlɪt | ckt | proposed |  | mocking shamans |  | "The / Chukchee have some idea" of "“mischievous” / (kurg̣-eñeˊñɪlɪt or kuˊñičh-eñeˊñɪlɪt" |
| Meeˊmhɪn | ckt | proposed |  |  | a character of the tale of the Scabby Shaman, who pays the shaman with a large reindeer-herd | "In the tale of the Scabby Shaman, Meeˊmhɪn pays for the services of the / shaman", Chukchee tale, unmarked |
| Hɪk | ckt | proposed |  | interjection of wonder |  | "The Chukchee / have a special word for these exclamations" after "“Hɪk, hɪk!”" |
| hɪk | ckt | proposed |  | interjection of wonder |  | "The Chukchee / have a special word for these exclamations" after "“Hɪk, hɪk!”" |
| Hɪč | ckt | proposed |  | interjection of wonder |  | "The Chukchee / have a special word for these exclamations" after "“Hɪč, hɪč!”" |
| hɪč | ckt | proposed |  | interjection of wonder |  | "The Chukchee / have a special word for these exclamations" after "“Hɪč, hɪč!”" |
| Qaiˊvo | ckt | proposed |  | of course |  | "The Chukchee / have a special word for these exclamations" "“Qaiˊvo” (“of course”)" |
| Emñoˊlɪk | ckt | proposed |  | certainly |  | "“Emñoˊlɪk” (“certainly”)" among the listeners' cries; "The Chukchee" word for these exclamations |
| oˊčɪtkɵk | ckt | proposed |  | to give answering calls | of the listeners' exclamations of approval during a shaman's performance | "The Chukchee / have a special word for these exclamations, — oˊčɪtkɵk (“to give answering / calls”)" |
| očɪtkɵˊlɪn | ckt | proposed |  |  | the participle of oˊčɪtkɵk: the one whose answering calls a performing shaman needs | "Without an očɪtkɵˊlɪn (participle), a Chukchee shaman" |
| Qoraˊwg̣e | ckt | proposed |  |  | a man's name: a shaman who made his "spirit" talk into the author's ear | "the shaman / Qoraˊwg̣e, previously spoken of" in the Chukchee chapter, unmarked |
| Kukuˊlpin | ckt | proposed |  | Shaman with Warts | a shaman of a Chukchee tale | "in the tale of the Shaman with Warts (Kukuˊlpin)" among "Chukchee shamans" tales, unmarked |
| moomg̣aˊtɪrg̣ɪn | ckt | proposed |  | gibbering | the quivering, fly-like sounds with which a "spirit" departs, and its chattering | "These sounds are called / by the Chukchee “gibbering” (moomg̣aˊtɪrg̣ɪn)" |
| aˊᵋtwet | ckt | proposed |  | canoe |  | "The Chukchee shamans have no special language of their own" "the drum is called aˊᵋtwet / (“canoe”)" |
| Tiluˊwg̣i | ckt | proposed |  |  | a man's name: a transformed shaman of Maritime origin from the Chukchee Peninsula, who lived as a woman | "The shaman Tiluˊwg̣i, of whom I shall speak again", Chukchee transformed shaman, unmarked |
| Enmuˊwg̣i | ckt | proposed |  |  | a man's name: a listener at a séance who had been vanquished in a wrestling-match | "Enmuˊwg̣i by name, who had recently / been vanquished in a wrestling-match", unmarked, in the Chukchee shamanism chapter |
| Akɪˊmlᴀkê | ckt | proposed |  | Marrowless |  | "Among the Reindeer Chukchee on the Wolverene River I knew a man / by the name of Akɪˊmlᴀkê"; unmarked |
| Uˊpuñe | und | ratified |  |  | a woman's name: a shaman at Indian Point, wife of a great Eskimo shaman | "I met only his wife, Uˊpuñe"; und, the editor's ruling 2026-12-25: the name's -ñe is the Chukchee "woman", but she is of Indian Point, where Chukchee and Eskimo intermarried much |
| Assuˊnaṛak | ypk | proposed |  |  | a man's name: a shaman of St. Lawrence Island | the editor's ruling, a Yupik name — a St. Lawrence Island shaman: "His name was Assuˊnaṛak"; native name given unmarked (rule 4) |
| yɪrkaˊᵋ-laˊul-vaˊɪrg̣ɪn | ckt | proposed |  | soft man being |  | "This is called “soft man being” (yɪrkaˊᵋ-laˊul-vaˊɪrg̣ɪn)"; unmarked |
| yɪrkaˊᵋ-laˊul | ckt | proposed |  | soft man |  | "“soft / man” (yɪrkaˊᵋ-laˊul) meaning a man transformed"; unmarked |
| ñeˊučhičä | ckt | proposed |  | similar to a woman |  | "“similar to a woman” (ñeˊučhičä)"; unmarked |
| qaˊčɪkɪčhêča | ckt | proposed |  | similar to a man |  | "“similar to a man” (qaˊčɪkɪčhêča)"; unmarked |
| Čaivuˊurg̣ɪn | ckt | proposed |  |  | a man's name: a young man of Indian Point told by a shaman to put on woman's dress | "A young man, by name Čaivuˊurg̣ɪn, a native of Indian Point"; name unmarked, rule 4 |
| Amoˊᵋlên | ckt | proposed |  |  | a man's name, the latter part of Kêr-Amoˊᵋlên | "“soft men” I met, or of whom I knew, had men’s names"; unmarked |
| Kêr-Amoˊᵋlên | ckt | proposed |  | Woman’s-Dress-Amoˊᵋlên | the name of a transformed man | "(Kêr-Amoˊᵋlên), the latter part / being a male name"; unmarked |
| keˊle-uwäˊᵋquč | ckt | proposed |  | keˊlᴇ-husband |  | "keˊlᴇ-husband (keˊle-uwäˊᵋquč)"; unmarked |
| Têluˊwg̣ê-Yaˊtirg̣ɪn | ckt | proposed |  | Yaˊtirg̣ɪn, husband of Tiluˊwg̣i |  | "for instance, Têluˊwg̣ê-Yaˊtirg̣ɪn"; unmarked name |
| Kokoˊlê-Yaˊtirg̣ɪn | ckt | proposed |  | Yaˊtirg̣ɪn, son of Kokoˊlê |  | "as, Kokoˊlê-Yaˊtirg̣ɪn (“Yaˊtirg̣ɪn, son of Kokoˊlê”)"; unmarked name |
| Kokoˊlê | ckt | proposed |  |  | a man's name: the father of Yaˊtirg̣ɪn | "“Yaˊtirg̣ɪn, son of Kokoˊlê”"; unmarked name |
| Eˊčhuk | ckt | proposed |  |  | a man's name: a shaman of transformed sex met at the Anui fair | "Another shaman of transformed sex was Eˊčhuk, whom I met at the / Anui fair"; unmarked |
| Keeˊᵋulin | ckt | proposed |  |  | a man's name: an old man of the village of Aˊčon who wore female dress | "Keeˊᵋulin, of the village of Aˊčon"; unmarked |
| shopoˊnach | itl | proposed |  | entrance-door of the Kamchadal winter hut |  | "derived, probably, from the Kamchadal word “shopoˊnach,”" |
| Rinsô | none | proposed |  |  | part of the name of Mamia Rinsô, a Japanese traveller of the early nineteenth century | a Japanese name, Mamia Rinsô, set in English prose |
| liˊñliñkin | ckt | proposed |  | taken to the heart |  | "as the Chukchee say, “taken to the heart” (liˊñliñkin)" |
| Peˊplu | ckt | proposed |  |  | a man's name: one who as a boy of fifteen fled a camp where all had died of disease | "One Peˊplu told / me that, when he was only fifteen"; unmarked |
| Kukuˊlpɪn | ckt | proposed |  |  | a shaman of Chukchee tales | "Thus Kukuˊlpɪn, in one of the tales"; "Instances of the swallowing of souls and bodies of men by shamans / frequently occur in Chukchee tales" |
| Perruˊper | ckt | proposed |  | Uria Brünnichi | a small bird, in a tale the assistant keˊlᴇ of a shaman | "a small bird, Perruˊper (Uria Brünnichi)"; unmarked native name in Chukchee tale |
| tuˊmg̣ᴀqäi | ckt | proposed |  | little fellow |  | "“little fellow” (tuˊmg̣ᴀqäi)"; unmarked |
| tumg̣e-neliˊlɪn | ckt | proposed |  | restorer of a little fellow |  | "“restorer of a little fellow” (tumg̣e-neliˊlɪn)"; unmarked |
| Aˊᵋttᴇn | ckt | proposed |  | dog |  | "Aˊᵋttᴇn (“dog”)"; among "names of animals" given as Chukchee protective names |
| Aˊᵋttᴇqäi | ckt | proposed |  | small dog |  | "Aˊᵋttᴇqäi / (“small dog”)"; unmarked |
| Keiˊñɪn | ckt | proposed |  | bear |  | "Keiˊñɪn (“bear”)"; unmarked |
| Êˊᵋhɪlhɪn | ckt | proposed |  | wolf |  | "Êˊᵋhɪlhɪn (“wolf”)"; unmarked |
| Roˊčhɪlêᵋn | ckt | proposed |  | that on the other shore | used as a personal name, referring to an "alien" tribe | "Roˊčhɪlêᵋn (that on the other / shore)"; unmarked name among "alien” tribes" names in Chukchee usage |
| Keˊle-ñeˊut | ckt | proposed |  | keˊlᴇ-woman |  | "Keˊle-ñeˊut / (“keˊlᴇ-woman”)"; unmarked |
| Kama-taˊhin | ckt | proposed |  | spirit’s limit |  | "Kama-taˊhin (“spirit’s limit”); among the Koryak, Kaˊmak"; Koryak marked only for the following form |
| Ñaw-rɪˊrkᴀ | ckt | proposed |  | she-walrus |  | "one / of the shamans was called Ñaw-rɪˊrkᴀ (“she-walrus”)"; unmarked |
| Valv-ɪnpɪnaˊčhɪn | ckt | proposed |  | raven old man |  | "another, Valv-ɪnpɪnaˊčhɪn / (“raven old man”)"; unmarked |
| uiˊwel | ckt | proposed |  | spells, | harmful magic acts, sent in a material shape against a person | "These latter are called in Chukchee uiˊwel" |
| oiwaˊčirg̣-êˊwg̣an | ckt | proposed |  | Spell Incantation |  | "“Spell Incantation” (oiwaˊčirg̣-êˊwg̣an)"; unmarked |
| aˊnñêna-êˊwg̣an | ckt | proposed |  | Anger Incantation |  | "“Anger Incantation” (aˊnñêna-êˊwg̣an)"; unmarked |
| hiuleˊt-reˊmkɪn | ckt | proposed |  | knowing ones |  | "“knowing ones” (hiuleˊt-reˊmkɪn, “knowing people”)"; unmarked |
| Raˊučha-ñaˊut | ckt | proposed |  | Chief Woman, | a supernatural woman of an incantation, living on a hummock | "Their names are given / as Raˊučha-ñaˊut and Kuˊča-ñaˊut"; unmarked |
| Kuˊča-ñaˊut | ckt | proposed |  |  | a supernatural woman of an incantation, living on a hummock, neighbor of Raˊučha-ñaˊut | "Their names are given / as Raˊučha-ñaˊut and Kuˊča-ñaˊut"; unmarked |
| Ñaˊrgɪnên | ckt | proposed |  | World | receives a dog killed in sacrifice | "sacrifice to the World / (Ñaˊrgɪnên)"; unmarked native form in a Chukchee funeral account |
| eiˊᵋut | ckt | proposed |  |  | a group of harmful incantations, to slow a rival or to curb the speed of the dead | "Two groups of harmful incantations have special names. One is called / eiˊᵋut"; Chukchee magic, unmarked |
| nineˊwg̣et | ckt | proposed |  |  | a group of harmful incantations worked with flesh taken from corpses | "The other group of harmful incantations in question are called nineˊwg̣et"; unmarked |
| Wuteˊl | ckt | proposed |  | name usually given to dogs of this color | a dog's name, called in a Chukchee tale; the color is brindle-wolf | "the name / usually given to dogs of this color"; Chukchee spell, unmarked |
| Peˊtki | ckt | proposed |  |  | a man's name: once a very fleet runner, met on the Wolverene River | "I met a man by the name of Peˊtki"; Chukchee runner on the Wolverene River |
| Toˊlɪño | ckt | proposed |  |  | a man's name: a reindeer-racer on the Wolverene River; also an assistant to the chief of the Anui clan | "Their names were / Toˊlɪño and Yaˊtirg̣ɪn"; Chukchee racers, unmarked |
| yɪtkoˊmk-uˊkwun | ckt | proposed |  | swinging-stone |  | "The Chukchee and the Eskimo alike use for this / the so-called “divining-stone” (yɪtkoˊmk-uˊkwun, literally, “swinging-stone”)"; unmarked native form |
| aˊn˙ai | ypk kpy | proposed |  | grandmother |  | the editor's ruling, the Eskimo and Koryak term: "known by the name of “grandmother” (aˊn˙ai)"; the book does not mark it as Koryak or Eskimo, so rule 4 gives Chukchee |
| taˊhrɪ-têlaˊn | ckt | proposed |  | descending road |  | "the tundra being the principal country / for the Chukchee people. It is called “descending road” (taˊhrɪ-têlaˊn)" |
| ičvuiˊg̣ɪn | ckt | proposed |  | mountain |  | "The ridge in the middle is called / “mountain” (ičvuiˊg̣ɪn)"; Chukchee divination by shoulder-blade, unmarked |
| aˊᵋmhê | ckt | proposed |  | bottom of bone |  | "is called “bottom of bone” (aˊᵋmhê)"; Chukchee divination, unmarked |
| rêˊtɪ-taaˊññɪrg̣ɪn | ckt | proposed |  | dream-echoes |  | "These two are even called “dream-echoes” (rêˊtɪ-taaˊññɪrg̣ɪn)" of the Chukchee thanksgiving ceremonial |
| liˊñliñqin | ckt | proposed |  | clinging to the heart |  | "things “clinging to the heart” / (liˊñliñqin)"; Chukchee taboos, unmarked |
| Vaˊɪrg̣ɪn | ckt | proposed |  | being, | addressed in an incantation | "O Vaˊɪrg̣ɪn! do not despise my demand"; Chukchee incantation; the book gives vaˊɪrg̣ɪn as Chukchee |
| Keᵋuteˊhɪn | ckt | proposed |  |  | a man's name: the teller of an incantation, on the Oˊnmɪlɪn Tundra | "Told by Keᵋuteˊhɪn (man) on the Oˊnmɪlɪn Tundra, 1901"; Chukchee narrator, unmarked |
| Tahraˊtirg̣ɪn | ckt | proposed |  |  | a man's name: Nikon Tahraˊtirg̣ɪn, teller of an incantation in the village Chikaˊyeva | "Told by Nikon Tahraˊtirg̣ɪn (man) in the village / Chikaˊyeva, on the Middle Anadyr, 1900"; Chukchee informant, unmarked |
| Wɪyêˊnto | ckt | proposed |  |  | a man's name: the teller of an incantation at Mariinsky Post | "Told by Wɪyêˊnto (man) at Mariinsky Post, 1900"; Chukchee informant, unmarked |
| Rɪteˊhrew | ckt | proposed |  |  | a man's name: the teller of an incantation in the village Chikaˊyeva | "Told by Rɪteˊhrew (man) in the village Chikaˊyeva"; Chukchee informant, unmarked |
| Aˊnɪqai | ckt | proposed |  |  | a man's name: the teller of an incantation at Mariinsky Post; also a palsied young man of the western Kolyma tundra | "Told by Aˊnɪqai (man) in Mariinsky Post, 1900"; and "even the Chukchee could keep warm" in the Aˊnɪqai passage; unmarked |
| Veˊlvuñe | ckt | proposed |  |  | a woman's name: the teller of an incantation in the village of Čeˊčin | "Told by Veˊlvuñe (woman) in the village of Čeˊčin"; Chukchee informant, unmarked |
| Keˊᵋulin | ckt | proposed |  |  | a man's name: a teller of incantations taken down in 1900 | "Told by Keˊᵋulin (man) in the village of Mɪˊs˙qᴀn, 1900"; Chukchee informant, unmarked |
| Qoˊtêrg̣ɪn | ckt | proposed |  |  | a man's name: a teller of incantations taken down in the village of Mɪˊs˙qᴀn in 1900 | "Told by Qoˊtêrg̣ɪn (man) in the village of Mɪˊs˙qᴀn, 1900"; Chukchee informant, unmarked |
| Kuˊčä-ñeˊut | ckt | proposed |  |  | the name in an incantation of a little old woman, “a Woman of the First Creation” | "a Woman of the First Creation, / Kuˊčä-ñeˊut by name"; Chukchee incantation spirit, unmarked |
| Ñeˊut | ckt | proposed |  | woman |  | "Ñeˊut (ñaˊut) means “woman.” It is an obsolete word, used only in composition with the names"; Chukchee names |
| ñaˊut | ckt | proposed | Ñeˊut |  |  | "Ñeˊut (ñaˊut) means “woman.” It is an obsolete word"; and "in female names, -ñeˊut -ñaˊut"; Chukchee names, unmarked |
| añaˊñ-vaˊɪrg̣ɪn | ckt | proposed |  | Godly Substance |  | "look down upon me with the Godly / Substance (añaˊñ-vaˊɪrg̣ɪn)"; built on vaˊɪrg̣ɪn, the book's Chukchee form |
| Karpaiˊñin | ckt | proposed |  |  | a bird with iron quills called on in an incantation; the author knows nothing else of it beyond a tale's mention of iron feathers | "The bird Karpaiˊñin! there comes Karpaiˊñin with iron quills"; Chukchee incantation, unmarked |
| êwg̣aˊnvu-vaˊɪrg̣ɪn | ckt | proposed |  | Being of Incantation |  | "the sacrifice to the Being of Incantation (êwg̣aˊnvu-vaˊɪrg̣ɪn)"; built on vaˊɪrg̣ɪn, Chukchee |
| Hɪyewteˊhɪn | ckt | proposed |  |  | a man's name: a teller of incantations at Mariinsky Post | "Told by Hɪyewteˊhɪn (man) at Mariinsky Post, 1900"; Chukchee informant, unmarked |
| Rɪkeˊwg̣ɪ | ckt | proposed |  |  | a man's name: a teller of incantations at Mariinsky Post | "Told by Rɪkeˊwg̣ɪ (man) at Mariinsky Post, 1900"; Chukchee informant, unmarked |
| Kamenvaˊt | ckt | proposed |  |  | a man's name: a Reindeer Chukchee in the Kolyma country who told an incantation | "Told by Kamenvaˊt, a Reindeer Chukchee, man, in the Kolyma Country, 1897" |
| Oiwaˊčirg̣-Êˊwg̣an | ckt | proposed | oiwaˊčirg̣-êˊwg̣an |  |  | "HARMFUL INCANTATION (Oiwaˊčirg̣-Êˊwg̣an)"; Chukchee incantation title, unmarked |
| Äqäˊññä | ckt | proposed |  |  | a woman's name: a teller of an incantation in the village of Čeˊčin | "Told by Äqäˊññä (woman) in the village of Čeˊčin, 1901"; Chukchee informant, unmarked |
| keimiˊtkin | ckt | proposed |  | Child-protecting Incantation |  | "“Child-protecting / Incantation” (keimiˊtkin êˊwg̣an)"; Chukchee birth ceremony |
| êˊwg̣an | ckt | proposed |  |  | the word in keimiˊtkin êˊwg̣an, “Child-protecting Incantation” | "“Child-protecting / Incantation” (keimiˊtkin êˊwg̣an)"; Chukchee, unmarked |
| Atčɪˊɪrg̣ɪn | ckt | proposed |  | The Hidden One | a man's name, one of those referring to the return of the deceased from another world | "the significance of / Chukchee names, male and female" |
| Roˊčhɪlɪn | ckt | proposed |  | The One from Another Shore | a man's name, one of those referring to the return of the deceased from another world | "the significance of / Chukchee names, male and female" |
| Reˊmkɪlɪn | ckt | proposed |  | Guest | a man's name, one of those referring to the return of the deceased from another world | "the significance of / Chukchee names, male and female" |
| Notalqoˊt | ckt | proposed |  | The One Standing up from the Ground | a man's name, one of those referring to the return of the deceased from another world | "the significance of / Chukchee names, male and female" |
| Raˊhtɪlɪn | ckt | proposed |  | The One Coming Home | a man's name, one of those referring to the return of the deceased from another world | "the significance of / Chukchee names, male and female" |
| Omrɪlqoˊt | ckt | proposed |  | The One Standing up Strong | a man's name, one of those referring to the return of the deceased from another world | "the significance of / Chukchee names, male and female" |
| Penelquˊt | ckt | proposed |  | The One Standing up after having Rested | a man's name, one of those referring to the return of the deceased from another world | "the significance of / Chukchee names, male and female" |
| Kɪtɪlquˊt | ckt | proposed |  | The One Standing up Suddenly | a man's name, one of those referring to the return of the deceased from another world | "the significance of / Chukchee names, male and female" |
| Nuvaˊt | ckt | proposed |  | The One Brought Back | a man's name, one of those referring to the return of the deceased from another world | "the significance of / Chukchee names, male and female" |
| Peˊlqᴀntɪ | ckt | proposed |  | The One Coming Back | a man's name, one of those referring to the return of the deceased from another world | "the significance of / Chukchee names, male and female" |
| Pañaˊnto | ckt | proposed |  | The One Restored from Fatigue | a man's name, one of those referring to the return of the deceased from another world | "the significance of / Chukchee names, male and female"; list of names; also "Atkaˊ-Pañaˊnto (“Lame / Pañaˊnto”)" |
| Vaaˊlɪrg̣ɪn | ckt | proposed |  | The One who has Rested | a man's name, one of those referring to the return of the deceased from another world | "the significance of / Chukchee names, male and female" |
| Hɪˊuqäi | ckt | proposed |  | The Unknown One | a man's name, one of those referring to the return of the deceased from another world | "the significance of / Chukchee names, male and female" |
| G̣ɪrg̣oˊl | ckt | proposed |  | The Upper One | a man's name, one of those referring to the return of the deceased from another world; also a well-to-do reindeer-breeder killed by his wife | "the significance of / Chukchee names, male and female" |
| Yetyeˊut | ckt | proposed |  | The One Coming | a woman's name, one of those referring to the return of the deceased from another world | "the significance of / Chukchee names, male and female" |
| Qutyeˊut | ckt | proposed |  | The One Standing up | a woman's name, one of those referring to the return of the deceased from another world | Chukchee personal name in the list "Birth › Names": "Qutyeˊut, / The One Standing up." |
| Roˊčhɪña | ckt | proposed |  | The Woman from the Other Shore | a woman's name, one of those referring to the return of the deceased from another world | Chukchee name in the list of names: "Roˊčhɪña, / The Woman from the Other Shore." |
| Raˊhtɪña | ckt | proposed |  | The Woman Coming Home | a woman's name, one of those referring to the return of the deceased from another world | Chukchee name, unmarked: "The Woman from the Other Shore. Raˊhtɪña, / The Woman Coming Home." |
| Hiˊuñe | ckt | proposed |  | The Unknown Woman | a woman's name, one of those referring to the return of the deceased from another world | Chukchee name, unmarked: "Hiˊuñe, / The Unknown Woman." |
| Tñeˊnteg̣rew | ckt | proposed |  | The One Descending from Dawn | a man's name, one of those relating to a coming from the other world | Chukchee male name, unmarked: "male names like these: — / Tñeˊnteg̣rew, The One Descending from Dawn." |
| Tñeˊnɪntɪn | ckt | proposed |  | The One Thrown from Dawn | a man's name, one of those relating to a coming from the other world | Chukchee male name, unmarked: "Tñeˊnɪntɪn, The One Thrown from Dawn." |
| Tñečeiˊvun | ckt | proposed |  | The One Coming Afoot from Dawn | a man's name, one of those relating to a coming from the other world | Chukchee male name, unmarked: "Tñečeiˊvun, The One Coming Afoot from Dawn." |
| Tñeruˊltɪn | ckt | proposed |  | The One Going Aside from Dawn | a man's name, one of those relating to a coming from the other world | Chukchee male name, unmarked: "Tñeruˊltɪn, The One Going Aside from Dawn." |
| Qêˊrg̣ɪnto | ckt | proposed |  | The One Coming out from the Light | a man's name, one of those relating to a coming from the other world | Chukchee name, unmarked: "Qêˊrg̣ɪnto, / The One Coming out from the Light." |
| Qêrg̣ukwaˊt | ckt | proposed |  | The One Sticking in the Light | a man's name, one of those relating to a coming from the other world | Chukchee name, unmarked: "Qêrg̣ukwaˊt, The One Sticking in the Light." |
| Tñeñeˊut | ckt | proposed |  | The Woman from Dawn | a woman's name, one of those relating to a coming from the other world | Chukchee women's name: "Names of the same class for women: — / Tñeñeˊut, The Woman from Dawn." |
| Qêˊrg̣ɪña | ckt | proposed |  | The Woman from Light | a woman's name, one of those relating to a coming from the other world | Chukchee women's name: "Qêˊrg̣ɪña, The Woman from Light." |
| Qêrg̣uˊkwa-ñaˊut | ckt | proposed |  | The Woman Sticking in Light | a woman's name, one of those relating to a coming from the other world | Chukchee women's name: "Qêrg̣uˊkwa-ñaˊut, The Woman Sticking in Light." |
| Omrɪˊɪrg̣ɪn | ckt | proposed |  | The Strong One | a name referring to a characteristic of the person | Chukchee name, unmarked: "Omrɪˊɪrg̣ɪn, The Strong One." |
| Aiñaˊɪrg̣ɪn | ckt | proposed |  | The (Loud) Crying One … “the clamoring one,” … the Clamoring-One | a man's name, borne by a war hero of the tales and by acquaintances of the author | Chukchee name, unmarked, of a Chukchee acquaintance and a tale hero: "One of my Chukchee acquaintances / from the western Kolyma tundra, Aiñaˊɪrg̣ɪn by name"; "The latter name means “the clamoring one,”" |
| Ranaˊwkurg̣ɪn | ckt | proposed |  | The Straight One | a name referring to a characteristic of the person | Chukchee name, unmarked: "Ranaˊwkurg̣ɪn, The Straight One."; also "The Camp of the Reindeer Chukchee" chapter |
| Oˊmrɪña | ckt | proposed |  | The Strong Woman | a name referring to a characteristic of the person | Chukchee women's name: "Oˊmrɪña, The Strong Woman." |
| Ranaˊwñaw | ckt | proposed |  | The Straight Woman | a name referring to a characteristic of the person | Chukchee women's name: "Ranaˊwñaw, The Straight Woman." |
| Taˊn˙ñitan | ckt | proposed | taˊn˙ñɪtan |  |  | protective name of an "alien" tribe given in Chukchee: "the names of “alien” tribes, / Aiˊwan, Taˊn˙ñitan, Eˊtel" |
| Keiˊñin | ckt | proposed | Keiˊñɪn |  |  | Chukchee animal name: "Keiˊñin / (“bear”)" |
| Yileˊil | ckt | proposed |  | marmot | an animal name given by shamans as a protective name | Chukchee animal name: "Yileˊil (“marmot”)" |
| Aˊttɪñe | ckt | proposed |  | dog woman | a woman's name given by shamans as a protective name | Chukchee woman's name: "Aˊttɪñe (“dog woman”)" |
| Yiˊleñe | ckt | proposed |  | marmot woman | a woman's name given by shamans as a protective name | Chukchee woman's name: "Yiˊleñe (“marmot woman”)" |
| Keˊleññä | ckt | proposed |  |  | a woman's name from keˊlᴇ, given by shamans as a protective name | Chukchee woman's name: "Keˊleññä (a woman’s name) from keˊlᴇ" |
| Äᵋqäˊwg̣i | ckt | proposed |  |  | a man's name from äˊᵋqä (“evil”), given by shamans as a protective name | Chukchee man's name: "Äᵋqäˊwg̣i, / Äᵋqäˊñña, from äˊᵋqä (“evil”)" |
| Äᵋqäˊñña | ckt | proposed |  |  | a woman's name, from äˊᵋqä “evil”; a protecting name given against evil spirits | Chukchee woman's name: "Äᵋqäˊñña, from äˊᵋqä (“evil”)" |
| äˊᵋqä | ckt | proposed |  | evil |  | Chukchee stem, unmarked: "from äˊᵋqä (“evil”)" |
| Veˊhɪtkɪ-ñew | ckt | proposed |  | Scratching-Woman |  | Chukchee shaman's name: "Veˊhɪtkɪ-ñew (Scratching-Woman), the male shaman / who has been mentioned several times before" |
| Wuˊkwun | ckt | proposed |  | Stone | a personal name taken from a material object | Chukchee name: "Wuˊkwun, / Stone." |
| Wuˊkwuqäi | ckt | proposed |  | Little Stone | a personal name; in a narrative, a man with a herd to whom the teller goes | Chukchee name: "Wuˊkwuqäi, Little Stone." |
| Uˊttäqäi | ckt | proposed |  | Splinter | a personal name taken from a material object | Chukchee name: "Uˊttäqäi, / Splinter." |
| Uˊttᴀñᴀ | ckt | proposed |  | Wooden Woman | a personal name taken from a material object | Chukchee name: "Uˊttᴀñᴀ, Wooden Woman." |
| Poiˊhɪn | ckt | proposed |  | Spear | a personal name taken from a material object | Chukchee name: "Poiˊhɪn, / Spear." |
| Vaˊlᴇ | ckt | proposed |  | Knife | a personal name taken from a material object | Chukchee name: "Vaˊlᴇ, / Knife." |
| Titiˊñᴀ | ckt | proposed |  | Needle | a woman's name taken from a material object | Chukchee name: "Titiˊñᴀ (fem.), Needle." |
| teg̣ɪn | ckt | proposed |  | limit | a suffix of men's names; the sense is the one it has in other compounds | Chukchee name suffix: "In names of males we find -teg̣ɪn -taˊg̣ɪn" |
| taˊg̣ɪn | ckt | proposed | teg̣ɪn |  |  | Chukchee name suffix: "-teg̣ɪn -taˊg̣ɪn (in other compounds, / signifying “limit”)" |
| n˙qew | ckt | proposed |  |  | a suffix of men's names, probably from nɪ-nqeˊw-qin “[he is] strong” | Chukchee name suffix: "-n˙qew -n˙qaw (probably from nɪ-nqeˊw-qin" |
| n˙qaw | ckt | proposed | n˙qew |  |  | Chukchee name suffix: "-n˙qew -n˙qaw (probably from nɪ-nqeˊw-qin" |
| nɪ-nqeˊw-qin | ckt | proposed |  | [he is] strong |  | Chukchee verb form: "nɪ-nqeˊw-qin, “[he is] strong”" |
| wg̣i | ckt | proposed |  |  | a suffix of men's names, of unknown origin | Chukchee name suffix: "-wg̣i -wg̣ê (origin unknown)" |
| wg̣ê | ckt | proposed | wg̣i |  |  | Chukchee name suffix: "-wg̣i -wg̣ê (origin unknown)" |
| ñeˊut | ckt | proposed |  | woman | a suffix of women's names; an obsolete word used only in composition | Chukchee suffix of women's names: "in female names, -ñeˊut -ñaˊut" |
| ññe | ckt | proposed |  | woman | a suffix of women's names | Chukchee suffix of women's names: "-ññe -ñña, -ñe -ña (all / signifying “woman”)" |
| ñña | ckt | proposed | ññe |  |  | Chukchee suffix of women's names: "-ññe -ñña, -ñe -ña (all / signifying “woman”)" |
| ñe | ckt | proposed |  | woman | the form the word for “woman” takes in combination, as in women's names | Chukchee: "-ñe -ña (all / signifying “woman”)"; "Ñew-miˊrg̣ɪn (ñe, ñew, “woman”)" |
| ña | ckt | proposed | ñe |  |  | Chukchee: "-ñe -ña (all / signifying “woman”)"; "It has only / the word ñeˊus˙qät (“woman”); in combination, also -ñew, -ñaw, -ñe, -ña" |
| tvaˊal | ckt | proposed |  | repose | a verbal stem used as a suffix of names, listed among those of women's names | Chukchee suffix: "-tvaˊal (verbal stem signifying “repose”)" |
| Qoraˊwg̣ê | ckt | proposed |  |  | a man's name, from qoraˊñɪ “reindeer”; one so called adopted his younger brother's little son | Chukchee name, unmarked: "Qoraˊwg̣ê, from qoraˊñɪ (“reindeer”)"; "one Qoraˊwg̣ê adopted the / little son of his younger brother" |
| qoraˊñɪ | ckt | proposed |  | reindeer |  | Chukchee word: "qoraˊñɪ (“reindeer”)" |
| Nuten˙qeˊw | ckt | proposed |  | strong on the ground |  | "in the Chukchee language" context of Names; "Nuten˙qeˊw (“strong on the ground”)", unmarked name |
| Nuteteˊhɪn | ckt | proposed |  | ground-limit |  | unmarked name in the Chukchee names chapter: "Nuteteˊhɪn (“ground-limit”)" |
| Nuteˊwg̣i | ckt | ratified |  |  | a man's name: in a tale a man of Chuvantzy stock; also one of a family's names from one stem | the editor's ruling: a man of Chuvantzy stock, his name's language unsettled — unmarked name in a list of family names "derived from the same stem: Nuteˊwg̣i"; p.166 "Nuteˊwg̣i, a man of Chuvantzy stock, went to a Chukchee strong man" leaves it unmarked; a Chukchee family name from nute- “ground” (2-245, beside Nuten˙qeˊw “strong on the ground”); a name that is a word takes the word's language, whatever its bearer's stock (the editor, 2026-12-23) |
| Nuˊte-ñeˊut | ckt | proposed |  |  | a personal name, listed among a family's names derived from one stem | unmarked in "derived from the same stem; for instance, Notalqoˊt, Nuten˙qeˊw, Nuteˊwg̣i, / Nuteteˊhɪn, Nuˊte-ñeˊut" |
| Notaˊtvaal | ckt | proposed |  |  | a personal name, listed among a family's names derived from one stem | unmarked in "Nuteteˊhɪn, Nuˊte-ñeˊut, Notaˊtvaal" |
| Qlaˊul | ckt | proposed |  | man |  | "Qlaˊul (“man”)" among names, then "have no significance in the Chukchee language" for another class; unmarked |
| Čaˊkɪhêt | ckt | proposed |  | sister |  | "Čaˊkɪhêt (“sister”)"; also "Čaˊkɪhêt Sister (said by male)" in the Chukchee relationship table |
| ᴇˊndiw | ckt | proposed |  | uncle |  | unmarked: "ᴇˊndiw (“uncle”), etc." |
| Čeˊqum | ckt | proposed |  |  | a personal name with no meaning in Chukchee, of a kind commoner among the Maritime Chukchee | unmarked name: "such as Čeˊqum, Qaˊpleq, Qaˊtɪk, Periˊ" (only a later pair is marked Eskimo) |
| Qaˊpleq | ckt | proposed |  |  | a personal name with no meaning in Chukchee, of a kind commoner among the Maritime Chukchee | unmarked name: "such as Čeˊqum, Qaˊpleq, Qaˊtɪk, Periˊ" |
| Qaˊtɪk | ckt | proposed |  |  | a personal name with no meaning in Chukchee, of a kind commoner among the Maritime Chukchee | unmarked name: "such as Čeˊqum, Qaˊpleq, Qaˊtɪk, Periˊ" |
| Periˊ | ckt | proposed |  |  | a personal name with no meaning in Chukchee, of a kind commoner among the Maritime Chukchee | unmarked name: "such as Čeˊqum, Qaˊpleq, Qaˊtɪk, Periˊ" |
| Čeˊple | ckt | proposed |  |  | a personal name, probably taken from the Eskimo, where it is Čaˊplak; found also among the Koryak | "Čeˊple (Chukchee), Čaˊplak (Eskimo)" |
| Čaˊplak | ypk | proposed |  |  | the Eskimo form of the personal name Čeˊple | "Čeˊple (Chukchee), Čaˊplak (Eskimo)" |
| Loloˊqai | ckt | proposed |  | little penis |  | "used freely among the Chukchee"; "Loloˊqai (“little penis”)" |
| Rɪh-ñoˊiñɪn | ckt | proposed |  | hairy anus |  | "used freely among the Chukchee" pet names: "Rɪh-ñoˊiñɪn / (“hairy anus”)" |
| Loˊlo | ckt | proposed |  | penis |  | "Loˊlo (“penis”)" among Chukchee pet names |
| Yaˊtirg̣ɪ̂n | ckt | proposed | Yaˊtirg̣ɪn |  |  | unmarked Chukchee name: "Yaˊtirg̣ɪ̂n, son of Kukuˊli" |
| Kukuˊli | ckt | proposed | Kokoˊlê |  |  | unmarked Chukchee name: "Yaˊtirg̣ɪ̂n, son of Kukuˊli" |
| Tatk-omruˊwg̣ê | ckt | proposed |  | Omruˊwg̣ê, son of Taˊtko |  | "a rich Chukchee by the name of Tatk-omruˊwg̣ê" |
| Omruˊwg̣ê | ckt | proposed |  |  | a man's name: borne by a son of Taˊtko, and by a camp owner called the Snotty-Nosed | unmarked Chukchee name: "Omruˊwg̣ê, son of Taˊtko"; p.085 "Omruˊwg̣ê’s camp on the tundra" |
| Taˊtko | ckt | proposed |  |  | a man's name: Omruˊwg̣ê's father; also named as father of three brothers who in 1894 gave a cousin reindeer | unmarked name: "Omruˊwg̣ê, son of Taˊtko"; "three brothers, sons of Taˊtko" in a Chukchee law passage |
| Notaiˊmê-ñaw | ckt | proposed |  | the wife of Notaiˊmen | a woman's name taken from her husband's | unmarked: "Notaiˊmê-ñaw, the wife of Notaiˊmen" |
| Notaiˊmen | ckt | proposed |  |  | a man's name: the husband of Notaiˊmê-ñaw | unmarked: "Notaiˊmê-ñaw, the wife of Notaiˊmen" |
| Tɪluˊwg̣ê-Yaˊtirg̣ɪn | ckt | proposed | Têluˊwg̣ê-Yaˊtirg̣ɪn |  |  | unmarked name: "Tɪluˊwg̣ê-Yaˊtirg̣ɪn (Yaˊtirg̣ɪn, husband of Tɪluˊwg̣ê)" |
| Tɪluˊwg̣ê | ckt | proposed | Tiluˊwg̣i |  |  | unmarked: "Yaˊtirg̣ɪn, husband of Tɪluˊwg̣ê" |
| peneˊelɪn | ckt | proposed |  | the ancient one |  | "called in Chukchee “the ancient one” (peneˊelɪn⁵)" |
| peniˊnelɪn | ckt kpy | proposed | peneˊelɪn |  |  | "In Koryak, with the necessary phonetic change, peniˊnelɪn"; ckt kpy by the editor's test of 2026-12-25 (the page says the Chukchee use it): "This also coincides with the female Chukchee" |
| eˊun-reˊmkɪn | ckt | proposed |  | principal inhabitant |  | unmarked native term: "“principal inhabitant” (eˊun-reˊmkɪn)" in the Chukchee funeral chapter |
| tanoˊmñᴀlɪn | ckt | proposed |  | fortifier |  | unmarked: "called the “fortifier” (tanoˊmñᴀlɪn)" |
| enaˊal | ckt | proposed |  |  | a household charm made of pieces cut from a dead person's dress, or a small skin figure of a fur shirt standing for the dead | unmarked household-charm term: "added to the household charms under the name of enaˊal" |
| palaˊwkun | ckt | proposed |  | enclosure of the dead one |  | unmarked: "“enclosure of the dead one” (palaˊwkun)" |
| tɪˊnmai | ckt | proposed |  | antlers’ store |  | unmarked: "“antlers’ store” (tɪˊnmai)" |
| Qeˊeqi | ckt | proposed |  |  | a female shaman, whose funeral place on the island of Aˊčon near Chaun Bay is marked by an old mound of antlers | unmarked name of a shaman on the island near Chaun Bay: "Qeˊeqi, a female shaman" |
| pênuˊkwun | ckt | proposed |  | hearth enclosure |  | unmarked: "“hearth enclosure” (pênuˊkwun)" in the Maritime Chukchee funeral section |
| kɪrñaiˊpu-waˊlɪn | ckt | proposed |  | that coming from the old male (buck) | the paternal line in the Chukchee system of relationship | unmarked relationship term: "“that coming from the old male (buck)” (kɪrñaiˊpu-waˊlɪn" |
| kɪrñeˊ-tuˊmg̣ɪn | ckt | proposed |  | old male [buck] mate |  | unmarked: "also / kɪrñeˊ-tuˊmg̣ɪn,¹ “old male [buck] mate”" |
| yaêlhêˊpu-waˊlɪn | ckt | proposed |  | that coming from the penis | the paternal line in the Chukchee system of relationship | unmarked: "“that coming from the penis” / (yaêlhêˊpu-waˊlɪn)" |
| kɪyolhêˊpu-waˊlɪn | ckt | proposed |  | that coming from the matrix | the maternal line in the Chukchee system of relationship | unmarked: "“that coming from the matrix” / (kɪyolhêˊpu-waˊlɪn)" |
| ᴇnneˊn-muˊʟɪlɪt | ckt | proposed |  | those of the same blood | the paternal relatives, after the blood used in sacrificial anointment | unmarked: "“those of the same / blood” (ᴇnneˊn-muˊʟɪlɪt)" |
| Kɪrñeˊ-tuˊmg̣ɪn | ckt | proposed |  | “old male [buck] mate” … “older relative;” | a term for the paternal line of relationship | unmarked footnote: "Kɪrñeˊ-tuˊmg̣ɪn or kɪrñaˊ-takaˊlhɪn means also generally “older relative;”" |
| kɪrñaˊ-takaˊlhɪn | ckt | proposed |  | older relative |  | unmarked footnote: "Kɪrñeˊ-tuˊmg̣ɪn or kɪrñaˊ-takaˊlhɪn means also generally “older relative;”" |
| kɪrñeˊ-yiˊčemit-tuˊmg̣ɪn | ckt | proposed |  | older brother |  | unmarked footnote: "kɪrñeˊ-yiˊčemit-tuˊmg̣ɪn, “older / brother.”" |
| takaˊlhɪn | ckt | proposed |  | “wife’s sister’s husband” … “brace-companion;” … “mate,” “companion” |  | "The Chukchee say that if one takaˊlhɪn sees the blood"; "takaˊlhɪn (“wife’s sister’s husband”)" |
| ᴇnnaˊn-yɪˊnlaᵋt | ckt | proposed |  | those of the same fire | people of the same paternal descent | unmarked: "“those of the same fire” / (ᴇnnaˊn-yɪˊnlaᵋt)" |
| Aᵋttuˊuʟɵᵋn | ckt | proposed |  | fore-goer |  | unmarked in the Chukchee relationship table: "Aᵋttuˊuʟɵᵋn (“fore-goer”) Forefather" |
| Yaˊaʟaᵋn | ckt | proposed |  | behind-goer |  | unmarked in the Chukchee relationship table: "Yaˊaʟaᵋn (“behind-goer”). Descendant" |
| Miˊrg̣ɪn | ckt | proposed |  | Grandfather and great-uncle |  | unmarked in the Chukchee relationship table: "Miˊrg̣ɪn¹ Grandfather and great-uncle" |
| Ñew-miˊrg̣ɪn | ckt | proposed |  | Grandmother and great-aunt |  | unmarked: "Ñew-miˊrg̣ɪn (ñe, ñew, “woman”) Grandmother and great-aunt" |
| ñew | ckt | proposed |  | woman |  | "Ñew-miˊrg̣ɪn (ñe, ñew, “woman”)"; p.037 "in combination, also -ñew, -ñaw, -ñe, -ña" for the Chukchee word ñeˊus˙qät |
| ᴇndiˊw | ckt | proposed |  | Uncle … paternal and maternal | also a man’s name: a Chukchee wanderer of a happy and serene disposition | unmarked term in the Chukchee list of relationship: "ᴇndiˊw Uncle,² paternal and maternal"; also a Chukchee wanderer's name: "ᴇndiˊw / by name" |
| ᴇččaiˊ | ckt | proposed |  | Aunt … paternal and maternal |  | unmarked term in the Chukchee list of relationship: "ᴇndiˊw Uncle,² paternal and maternal. / ᴇččaiˊ" |
| ᴇʟɪˊhɪn | ckt | proposed |  | Father |  | unmarked relationship term: "ᴇʟɪˊhɪn (address: aˊtê, “papa”)" |
| aˊtê | ckt | proposed |  | papa |  | unmarked, "aˊtê and äˊmmê are used mostly by young children" |
| ᴇʟaˊ | ckt | proposed |  | Mother |  | unmarked relationship term: "ᴇʟaˊ (address: äˊmmê, “mamma”)" |
| äˊmmê | ckt | proposed |  | mamma |  | unmarked, "aˊtê and äˊmmê are used mostly by young children" |
| ᴇʟɪˊhɪt | ckt | proposed |  | “fathers” … Parents |  | unmarked relationship term: "ᴇʟɪˊhɪt (“fathers”)" |
| Yiˊčemit-tuˊmg̣ɪn | ckt | proposed |  | “fellow-brother” … Brother |  | unmarked relationship term: "Yiˊčemit-tuˊmg̣ɪn⁵ (“fellow-brother”)" |
| ɪneˊelin | ckt | proposed |  | elder brother | also said of an elder sister | unmarked relationship term: "ɪneˊelin (“elder brother”)" |
| ᴇʟeˊñi | ckt | proposed |  | younger brother |  | unmarked relationship term: "ᴇʟeˊñi (“younger brother”)" |
| ɪˊnpɪčɪ-čaˊkɪhêt | ckt | proposed |  | Elder sister (said by male) |  | unmarked relationship term: "ɪˊnpɪčɪ-čaˊkɪhêt Elder sister" |
| Wuˊthɪtčä-čaˊkɪhêt | ckt | proposed |  | Middle sister (said by male) |  | unmarked relationship term: "Wuˊthɪtčä-čaˊkɪhêt or wuˊthɪtčeᵋn Middle sister" |
| wuˊthɪtčeᵋn | ckt | proposed |  | Middle sister (said by male) … “the middle (brother).” |  | unmarked relationship term: "wuˊthɪtčeᵋn, “the middle / (brother)" |
| Ñêˊnča-čaˊkɪhêt | ckt | proposed |  | “younger sister” … (said by male) |  | unmarked relationship term: "Ñêˊnča-čaˊkɪhêt (“younger sister”)" |
| Čaˊkêt-tɵˊmg̣ɪn | ckt | proposed |  | “sister-mate” … Sister (said by female) |  | unmarked relationship term: "Čaˊkêt-tɵˊmg̣ɪn (“sister-mate”)" |
| ɪˊnpɪčɪ-čaˊkêt-tɵˊmg̣ɪn | ckt | proposed |  | “elder sister-mate” … Elder sister (said by female) |  | unmarked relationship term: "ɪˊnpɪčɪ-čaˊkêt-tɵˊmg̣ɪn (“elder sister-mate”)" |
| ᴇʟɪˊw-miˊrg̣ɪn | ckt | proposed |  | paternal grandfather |  | unmarked: "One can also say ᴇʟɪˊw-miˊrg̣ɪn (“paternal grandfather”)" |
| ᴇʟaˊ-mêˊrg̣ɪn | ckt | proposed |  | maternal grandfather |  | unmarked: "ᴇʟaˊ-mêˊrg̣ɪn (“maternal grandfather”)" |
| apaiˊñɪn | ckt | proposed |  | grandfather | a children’s word, an augmentative from eˊpᴇ (“father”) | unmarked: "Children use also the terms apaiˊñɪn (“grandfather”)" |
| epeˊqäi | ckt kpy | proposed |  | grandmother | a children’s word, a diminutive from eˊpᴇ (“father”) | children's term, but "belongs rather to the Koryak language"; "epeˊqäi (“grandmother”)"; ckt kpy by the editor's test of 2026-12-25 (the page says the Chukchee use it): "Children use also the terms" |
| eˊpᴇ | ckt | proposed |  | father |  | unmarked base form: "from eˊpᴇ / (“father”)" |
| ᴇʟɪˊhɪndiw | ckt | proposed |  | paternal uncle |  | unmarked: "distinguished as ᴇʟɪˊhɪndiw (“paternal uncle”)" |
| ᴇʟaˊndêw | ckt | proposed |  | maternal uncle |  | unmarked: "ᴇʟaˊndêw (“maternal uncle”)" |
| Äˊmmê | ckt | proposed | äˊmmê |  |  | unmarked: "Äˊmmê probably means the mother’s breast" |
| ɪnpɪnaˊčhɪn | ckt | proposed |  | old man |  | unmarked, in a Chukchee man's speech on p. 3-011 and the note: "ɪnpɪnaˊčhɪn and ɪnpɪñeˊ" |
| ɪnpɪñeˊ | ckt | proposed |  | old woman |  | unmarked: "ɪnpɪnaˊčhɪn and ɪnpɪñeˊ" |
| ɪnp | ckt | proposed |  |  | a root, that of the adjective nɪˊnpɪqên (“he is old”) | unmarked root: "ɪnp, the root of the adjective nɪˊnpɪqên (“he is old”)" |
| nɪˊnpɪqên | ckt | proposed |  | he is old |  | unmarked: "nɪˊnpɪqên (“he is old”)" |
| Tuˊmg̣ɪtum | ckt | proposed | tuˊmg̣ɪtum |  |  | unmarked: "Tuˊmg̣ɪtum (pl. tuˊmg̣ɪt, stem tuˊmg̣ɪ) means “companion,”" |
| tuˊmg̣ɪt | ckt | proposed |  |  | the plural of tuˊmg̣ɪtum (“companion”) | unmarked: "Tuˊmg̣ɪtum (pl. tuˊmg̣ɪt, stem tuˊmg̣ɪ)" |
| tuˊmg̣ɪ | ckt | proposed |  |  | the stem of tuˊmg̣ɪtum (“companion”) | unmarked stem: "Tuˊmg̣ɪtum (pl. tuˊmg̣ɪt, stem tuˊmg̣ɪ)" |
| g̣ŭmniˊn | ckt | proposed |  |  | the first word of g̣ŭmniˊn tuˊmg̣ɪtum (“my mate”), as a husband speaks of his wife | unmarked: "calls her g̣ŭmniˊn tuˊmg̣ɪtum (my mate”)" |
| tuˊmg̣ɪtum | ckt | proposed |  | “companion,” “mate,” also “kinsman.” |  | unmarked: "calls her g̣ŭmniˊn tuˊmg̣ɪtum" |
| G̣etuˊmg̣ɪlin | ckt | proposed |  | “one with companions,” “one with kinsmen,” “one with influence.” |  | unmarked: "G̣etuˊmg̣ɪlin / means “one with companions,”" |
| ɪneˊelit | ckt | proposed |  | all brothers older than myself |  | unmarked plural: "all brothers older than myself / are my ɪneˊelit" |
| ᴇʟeˊnyut | ckt | proposed |  | all brothers younger than myself |  | unmarked plural: "are my ᴇʟeˊnyut (pl.)" |
| ênaˊn-ɪnaˊalɪn | ckt | proposed |  | the oldest brother |  | unmarked: "ênaˊn-ɪnaˊalɪn, “the oldest brother;”" |
| ênaˊn-ᴇʟaˊñê | ckt | proposed |  | the youngest brother |  | unmarked: "ênaˊn-ᴇʟaˊñê, “the youngest brother;”" |
| ɪniˊnelin | ckt | proposed | ɪneˊelin |  |  | "pronounced by women ɪniˊnelin, according to the rules of female pronunciation" in Chukchee |
| Wuˊthɪtčä-čaˊkêt-tɵˊmg̣ɪn | ckt | proposed |  | “middle sister-mate” … Middle sister (said by female) |  | unmarked: "Wuˊthɪtčä-čaˊkêt-tɵˊmg̣ɪn (“middle sister-mate”)" |
| Ñêˊnča-čaˊkêt-tɵˊmg̣ɪn | ckt | proposed |  | “younger sister-mate” … Younger sister (said by female) |  | unmarked: "Ñêˊnča-čaˊkêt-tɵˊmg̣ɪn (“younger sister-mate”)" |
| Yêᵋˊlhɪ-tɵˊmg̣ɪn | ckt | proposed |  | “cousin-mate” … Male cousin, paternal and maternal |  | unmarked: "Yêᵋˊlhɪ-tɵˊmg̣ɪn (“cousin-mate”)" |
| Yêᵋˊlo | ckt | proposed |  | Male cousin, paternal and maternal |  | unmarked: "Yêᵋˊlo Male cousin" |
| Ñaw-yêᵋˊlhɪ-tɵˊmg̣ɪn | ckt | proposed |  | Female cousin, paternal and maternal | the term in respect to male cousins | unmarked: "Ñaw-yêᵋˊlhɪ-tɵˊmg̣ɪn (in respect to male cousins)" |
| Eˊkɪk | ckt | proposed |  | Son |  | unmarked: "Eˊkɪk Son" |
| Ñeˊekɪk | ckt | proposed |  | Daughter |  | unmarked: "Ñeˊekɪk Daughter" |
| ᴇʟuˊê | ckt | proposed |  | Grandson and nephew. |  | unmarked: "ᴇʟuˊê (pl. ᴇʟuˊwg̣ot) Grandson" |
| ᴇʟuˊwg̣ot | ckt | proposed |  |  | plural of ᴇʟuˊê, “grandson and nephew” | unmarked: "ᴇʟuˊê (pl. ᴇʟuˊwg̣ot)" |
| Ñauʟuˊê | ckt | proposed |  | Grand-daughter and niece. |  | unmarked: "Ñauʟuˊê Grand-daughter and niece" |
| ᴇʟoˊo-tɵˊmg̣ɪn | ckt | proposed |  | Parents’ cousin’s son. |  | unmarked: "ᴇʟoˊo-tɵˊmg̣ɪn² Parents’ cousin’s son" |
| Ñauʟoˊo-tɵˊmg̣ɪn | ckt | proposed |  | Parents’ cousin’s daughter. |  | unmarked native kinship term in "Parents’ cousin’s daughter." |
| yičemreˊt | ckt | proposed |  | company of brothers |  | unmarked term in "Thus, yičemreˊt, “company of brothers;”" |
| čakêˊttɪrat | ckt | proposed |  | company of sisters |  | unmarked term in "čakêˊttɪrat, “company / of sisters”" |
| yêᵋˊlhɪrat | ckt | proposed |  | company of male cousins |  | unmarked term in "yêᵋˊlhɪrat, “company of male / cousins;”" |
| kmiˊñɪn | ckt | proposed |  | “boy,” “child” |  | unmarked, "k shortened for kmiˊñɪn, “boy,” “child”" |
| yɪˊlhɪ | ckt | proposed |  | “link,” “junction.” | the stem that designates the fourth degree of relationship | unmarked stem: "designated by means of the stem / yɪˊlhɪ" |
| yɪˊlhɪ-miˊrg̣ɪn | ckt | proposed |  | great-grandfather |  | unmarked term: "yɪˊlhɪ-miˊrg̣ɪn, “great-grandfather;”" |
| yɪlh-ᴇʟuˊê | ckt | proposed |  | great-grandson |  | unmarked term: "yɪlh-ᴇʟuˊê, “great-grandson;”" |
| yɪlhɪʟoˊo-tɵˊmg̣ɪn | ckt | proposed |  | male cousin twice removed |  | unmarked term: "yɪlhɪʟoˊo-tɵˊmg̣ɪn, “male cousin twice removed,”" |
| čičeˊtkin | ckt | proposed |  | kinsman |  | unmarked term: "or čičeˊtkin, čičeˊʟeñ, “kinsman.”" |
| čičeˊʟeñ | ckt | proposed |  | kinsman |  | unmarked term: "čičeˊtkin, čičeˊʟeñ, “kinsman.”" |
| lqäl | ckt | proposed |  | intended for | a suffix that designates all degrees of step-relations | unmarked suffix: "the suffix -lqäl, meaning / “intended for.”" |
| ᴇʟɪˊhɪlqäl | ckt | proposed |  | step-father |  | unmarked term: "ᴇʟɪˊhɪlqäl, “step-father;”" |
| ᴇʟaˊlqäl | ckt | proposed |  | step-mother … another wife of my father | the second sense is in polygamous families | unmarked term: "ᴇʟaˊlqäl, step-mother,”" |
| eˊkkelqäl | ckt | proposed |  | step-son |  | unmarked term: "eˊkkelqäl, “step-son;”" |
| ñeeˊkkelqäl | ckt | proposed |  | step-daughter |  | unmarked term: "ñeeˊkkelqäl, “step-daughter;”" |
| yiˊčemit-tuˊmg̣älqäl | ckt | proposed |  | step-brother |  | unmarked term: "yiˊčemit-tuˊmg̣älqäl, “step-brother;”" |
| čakêˊttɪlqäl | ckt | proposed |  | step-sister | the term used in respect to the brother | unmarked term: "čakêˊttɪlqäl, / “step-sister”" |
| ñew-miˊrg̣ɪlqäl | ckt | proposed |  | step-grandmother |  | unmarked term: "Even ñew-miˊrg̣ɪlqäl, “step-grand- / mother,” is often used" |
| Mataˊlɪn | ckt | proposed |  | Father-in-law. |  | unmarked term in "Mataˊlɪn⁵ Father-in-law." |
| Ñaw-mataˊlɪn | ckt | proposed |  | Mother-in-law. |  | unmarked term in "Ñaw-mataˊlɪn Mother-in-law." |
| ɪntuˊulpᴇr | ckt | proposed |  | Son-in-law. |  | unmarked term in "ɪntuˊulpᴇr Son-in-law." |
| ɪnteˊ | ckt | proposed |  | Daughter-in-law. |  | unmarked term in "ɪnteˊ Daughter-in-law." |
| Aačêˊw-mataˊlɪn | ckt | proposed |  | Brother-in-law. |  | unmarked term in "Aačêˊw-mataˊlɪn⁶ Brother-in-law." |
| Ñaučhän-mataˊlɪn | ckt | proposed |  | Sister-in-law. |  | unmarked term in "Ñaučhän-mataˊlɪn⁶ / Sister-in-law." |
| Takaˊlhɪn | ckt | proposed |  | Husband of wife’s sister … “brace-companion;” |  | "Men married to two sisters call each other takaˊlhɪn." in the Chukchee kinship system, unmarked |
| Umiˊrit | ckt | proposed |  | Son-in-law’s or daughter-in-law’s father. |  | unmarked term in "Umiˊrit Son-in-law’s or daughter-in-law’s father." |
| Ñeumiˊrit | ckt | proposed |  | Son-in-law’s or daughter-in-law’s mother. |  | unmarked term in "Ñeumiˊrit (“woman umiˊrit”)" |
| umiˊrit | ckt | proposed | Umiˊrit |  |  | unmarked term in "(“woman umiˊrit”) Son-in-law’s" |
| ñawˊg̣êl | ckt | proposed | ñaw-yêᵋˊlhɪ |  |  | "Women use the term ñawˊg̣êl, which is the female pronunciation" |
| ñaw-yêᵋˊlhɪ | ckt | proposed |  |  | a kinship term for a female cousin | "female pronunciation of ñaw-yêᵋˊlhɪ" |
| ᴇʟuˊwg̣o-tɵˊmg̣ɪn | ckt | proposed | ᴇʟoˊo-tɵˊmg̣ɪn |  |  | "Female pronunciation, ᴇʟuˊwg̣o-tɵˊmg̣ɪn." |
| ᴇʟoo | ckt | proposed |  |  | a form the page calls related to ᴇʟuˊe, the term for a grandson or nephew | unmarked: "ᴇʟoo and ᴇʟuˊe are related." |
| ᴇʟuˊe | ckt | proposed |  |  | a kinship term the page sets beside ᴇʟoo and calls related to it (3-005) | unmarked: "ᴇʟoo and ᴇʟuˊe are related." |
| ñauʟuˊwg̣o-tɵˊmg̣ɪn | ckt | proposed | Ñauʟoˊo-tɵˊmg̣ɪn |  |  | "Female pronunciation, ñauʟuˊwg̣o-tɵˊmg̣ɪn." |
| uwäˊᵋqučilqäl | ckt | proposed |  | “intended for husband” … “bridegroom;” |  | unmarked: "uwäˊᵋqučilqäl (“intended for husband”)" |
| ñeˊwänlɪqäl | ckt | proposed |  | “intended for wife” … “bride.” |  | unmarked: "ñeˊwänlɪqäl (“intended for wife”)" |
| mataˊrkɪn | ckt | proposed |  | “thou takest,” “thou takest to wife” |  | "From the verb mataˊrkɪn" |
| Aaˊčêk | ckt | proposed |  | young man |  | unmarked: "Aaˊčêk means “young man;”" |
| ñeˊus˙qät | ckt | proposed |  | woman |  | unmarked in all three places: "ñeˊus˙qät means “woman.”", "It has only / the word ñeˊus˙qät", "variation of the word ñeˊus˙qät" |
| ᴇndêw-mataˊlɪn | ckt | proposed |  | wife’s uncle |  | unmarked: "say also ᴇndêw-mataˊlɪn (“wife’s uncle”)" |
| ᴇččaiˊñaw-mataˊlɪn | ckt | proposed |  | wife’s aunt |  | unmarked: "ᴇččaiˊñaw-mataˊlɪn (“wife’s aunt”)" |
| mataˊlit | ckt | proposed |  | Relatives by affinity | plural | unmarked: "called collectively mataˊlit (pl.)" |
| mataˊlɪ-raˊmkɪn | ckt | proposed |  | affinity people | a collective name for relatives by affinity | unmarked: "mataˊlɪ-raˊmkɪn / (“affinity people”)" |
| Pɪtkaˊ-takaˊlhɪn | ckt | proposed |  | “twin-brother” (literally, “double-companion”) |  | unmarked: "Pɪtkaˊ-takaˊlhɪn signifies “twin-brother”" |
| kɪrñaˊ-yêˊčamêt-tɵmg̣êˊpu | ckt | proposed |  |  | part of a saying with takaˊlhɪn, rendered whole as “man of the wife’s sister (is) of the old-male-brother beyond” | unmarked proverb: "Takaˊlhɪn kɪrñaˊ-yêˊčamêt-tɵmg̣êˊpu paˊroč signifies" |
| paˊroč | ckt | proposed |  |  | the last word of a Chukchee phrase about men married to sisters, translated only as a whole, “man of the wife’s sister (is) of the old-male-brother beyond” | unmarked proverb: "tɵmg̣êˊpu paˊroč signifies" |
| rɪlteˊl-tɵˊmg̣ɪn | ckt | proposed |  | fall-companion | in an old proverb, said of the man married to one’s wife’s sister: the two are to fight and fall together | unmarked proverb: "ɪñkɪ rɪlteˊl-tɵˊmg̣ɪn" ; "The Chukchee say that if one takaˊlhɪn" |
| takaˊlhɪt | ckt | proposed |  | husbands of wife-sisters |  | unmarked: "between the takaˊlhɪt" and "relatives by marriage (takaˊlhɪt," |
| raˊyɪrɪn | ckt | proposed |  | “houseful,” or simply “those in the house” | the Chukchee term for the family | unmarked: "The family is designated as raˊyɪrɪn" |
| yaraˊ-tɵˊmg̣ɪt | ckt | proposed |  | house-mates |  | "The family is designated as raˊyɪrɪn" in the Chukchee family chapter |
| vaˊrat | ckt | proposed |  | collection of those who are together |  | "The Chukchee vaˊrat may perhaps be called an embryo of a clan" |
| vaˊrkin | ckt | proposed |  | thou art |  | "Va is the / root of the verb vaˊrkin"; Chukchee family-group passage |
| ᴇnaˊn-varaˊtkên | ckt | proposed |  | one of the same vaˊrat |  | "A member of the same family-group is called ᴇnaˊn-varaˊtkên"; Chukchee vaˊrat |
| reˊmkɪn | ckt | proposed |  | “people,” “folk” |  | "for the latter / idea there exists another word, reˊmkɪn"; Chukchee passage |
| čiˊn-yɪrɪn | ckt | proposed |  | collection of those who take part in blood-revenge |  | "Still another term / for the family-group is more characteristic. It is čiˊn-yɪrɪn"; Chukchee blood-revenge group |
| Čin | ckt | proposed |  | blood-revenge | the stem of the word liˊñliñ (“heart”), also used for blood-revenge | "Čin is the stem of the word liˊñliñ" in the Chukchee passage |
| liˊñliñ | ckt | proposed |  | heart |  | "Čin is the stem of the word liˊñliñ" |
| Liˊñɪlɪn | ckt | proposed |  | blood-avenger |  | "Liˊñɪlɪn means “blood-avenger.”" in the Chukchee passage |
| Kraˊtɪčhɪn | ckt | proposed |  |  | the first word of the proverb “The group of boys is disposed to scoff”, said of brothers and cousins of one family-group | "A proverb says, “The group of boys / is disposed to scoff” (Kraˊtɪčhɪn nɪkoˊraqên)" after "The Chukchee vaˊrat" |
| nɪkoˊraqên | ckt | proposed |  |  | the second word of the proverb “The group of boys is disposed to scoff” | "is disposed to scoff” (Kraˊtɪčhɪn nɪkoˊraqên)" Chukchee proverb |
| kuwliˊkɪlɪn | ckt | proposed |  | lonesome one |  | "the lonesome one (kuwliˊkɪlɪn)" in the Chukchee family-group passage |
| č | none | proposed |  |  |  | the letter, discussed in English, not a word |
| Kauˊno | ckt | proposed |  |  | a man’s name: a very old herd-owner in a camp on the Oloi River | "in a camp on the Oloi River, a man named / Kauˊno" Chukchee camp |
| Yurg̣umteˊq | ckt | proposed |  | Foolish one! |  | "“Foolish one!” (Yurg̣umteˊq) they added quite good-humoredly" Chukchee camp |
| Qailoˊqɪm | ckt | proposed |  |  | a word of the sentence “What is to be done?”, rendered literally with miˊñkri as “Of course how” | "(Qailoˊqɪm, miˊñkri, ɪnpɪnaˊčhɪn)" said of an old Chukchee man |
| miˊñkri | ckt | proposed |  |  | a word of the sentence “What is to be done?”, rendered literally with Qailoˊqɪm as “Of course how” | "(Qailoˊqɪm, miˊñkri, ɪnpɪnaˊčhɪn)" Chukchee phrase |
| Atkaˊ-Pañaˊnto | ckt | proposed |  | Lame Pañaˊnto |  | "his name was Atkaˊ-Pañaˊnto (“Lame / Pañaˊnto”)" Chukchee old man |
| Yɪrˊmᴇ | ckt | proposed |  |  | a man’s name: an old Maritime Chukchee at Mariinsky Post, crippled by frozen feet | "at Mariinsky Post I saw / an old man with crutches, a certain Yɪrˊmᴇ" Chukchee man |
| Ñeˊus˙qät | ckt | proposed |  |  | the first word of the saying “Since you are a woman, be silent”, said to a woman who answers back | "“Since you are a woman, be silent” (Ñeˊus˙qät tuˊri" Chukchee saying |
| tuˊri | ckt | proposed |  |  | a word of the saying “Since you are a woman, be silent” | "“Since you are a woman, be silent” (Ñeˊus˙qät tuˊri" Chukchee saying |
| äquˊlike | ckt | proposed |  |  | the last word of the saying “Since you are a woman, be silent” | "(Ñeˊus˙qät tuˊri, / äquˊlike)" Chukchee saying |
| Omrêlqoˊt | ckt | proposed |  |  | a man’s name: a rich Chukchee reindeer-owner | "The Chukchee Omrêlqoˊt / was among those present"; a Chukchee reindeer-owner |
| Moroˊn | ckt | proposed |  |  | a man’s name: a Chukchee on the Wolverene River who lost his wife in an influenza epidemic | "an epidemic of influenza appeared among the Chukchee" / "A man, Moroˊn by name" |
| lig̣liqqäiti | ckt | proposed |  | little eggs |  | "The endearing / term for children frequently used in common parlance is “little eggs” (lig̣liqqäiti)" |
| Eleˊndi | ckt | proposed |  |  | a man’s name: the hero of the Chukchee tale “Eleˊndi and His Sons” | "the Chukchee tale about “Eleˊndi and his Sons”"; a Reindeer Chukchee hero |
| Taˊn˙ñɪn | ckt | proposed |  |  | an enemy of alien tribe in Chukchee tales; the author takes those of the war tales for Russian Cossacks or, more often, Reindeer Koryak | "the wars of the Reindeer Chukchee with Taˊn˙ñɪt" in the Chukchee tales |
| Tan˙ñɪn | ckt | proposed |  |  | the same word as Taˊn˙ñɪn, printed without its stress mark: the enemy warrior of a tale | "cut the skin on the fore- / head of the Tan˙ñɪn" in the Chukchee tale told on Position of Children |
| Kelhɪˊm | ckt | proposed |  |  | a man’s name: an acquaintance of the author’s on the Dry Anui River | "one of my acquaintances, Kelhɪˊm by name" on the Dry Anui River, Chukchee camp |
| Kɪʟeˊp | ckt | proposed |  |  | a man’s name: the son of Kelhɪˊm, a young herdsman expelled from his father’s camp | "his son Kɪʟeˊp, a young man of twenty" of a Chukchee camp |
| kɪˊtkau | ckt | proposed |  | hard return |  | "(kɪˊtkau, / literally, “hard return”)" Chukchee "redemption price" |
| Čeiˊpu | ckt | proposed |  |  | a man’s name: a Chukchee of the Dry Anui country who expelled his eldest son | "A man, Čeiˊpu by name, expelled his eldest son" Chukchee camp |
| Nuwaˊt | ckt | proposed |  |  | a man’s name: the eldest son of Čeiˊpu | "his eldest son, Nuwaˊt" of Čeiˊpu, Chukchee camp |
| Yoˊnlɪ | ckt | proposed |  |  | a man’s name: a rich reindeer-breeder | "a rich reindeer-breeder, Yoˊnlɪ" Chukchee |
| Aiˊo | ckt | proposed |  |  | a man’s name: a camp neighbor on the western tundra whose small son was adopted | "a small boy of his camp neighbor Aiˊo" on the western tundra, Chukchee |
| Äqäˊwg̣i | ckt | proposed |  |  | a man’s name: the younger brother of Qoraˊwg̣ê, who adopted his little son | "one Qoraˊwg̣ê adopted the / little son of his younger brother Äqäˊwg̣i" Chukchee people |
| Eiñewg̣i | ckt | proposed |  |  | a man’s name: a Chukchee who adopted the son of his second cousin | "another man, Eiñewg̣i by name, adopted" among the people met, Chukchee |
| Aqačaˊut | ckt | proposed |  |  | a boy’s name: the adopted son of Eiñewg̣i | "adopted Aqačaˊut, the son of his second- / cousin" Chukchee |
| Taˊlo | ckt | proposed |  |  | a man’s name: the hero of a Chukchee tale, a lost child brought up by a Taˊn˙ñɪn | "tale of “Taˊlo, the Taˊn˙ñɪn Nursling,”" a Chukchee tale about "fugitive Chukchee" |
| rɪmaiñaˊwg̣o | ckt | proposed |  |  | the last word of the Chukchee title of the tale of Taˊlo, the adopted child of a Taˊn˙ñɪn | "the adopted child of a Taˊn˙ñɪn (Taˊlo, Taˊn˙ñɪn / rɪmaiñaˊwg̣o)" Chukchee tale |
| Omrɪtaˊhɪn | ckt | proposed |  |  | a man’s name: the father by birth of Taˊlo in the tale | "“I am / Omrɪtaˊhɪn’s son." a Chukchee in the tale of Taˊlo |
| Yäkuˊnnin | ckt | proposed |  | the chief of the Cossacks | the name Chukchee tales give to Major Pavlutsky | "Almost all tales mention the name of Yäkuˊnnin, the chief of the Cossacks" in Chukchee tales |
| vêrêˊtɪrg̣ɪn | ckt | proposed |  | single fight |  | "It is called vêrêˊtɪrg̣ɪn (“single fight”)" Chukchee voluntary death |
| Mɪnmarauˊmɪk | ckt | proposed |  | Let us have a single fight | said by one who wishes to die a voluntary death, and understood as a request to be killed | "“Let us have a single fight” / (Mɪnmarauˊmɪk)" Chukchee expression |
| ɪlveˊnu | ckt | proposed |  |  | a word of the request to be killed “Since like a wild reindeer I became for thee” | "“Since like a wild reindeer I became for thee” (Čeˊñet- / ɪm ɪlveˊnu ineˊlhɪiᵋ)" Chukchee request formula |
| ineˊlhɪiᵋ | ckt | proposed |  |  | the last word of the requests to be killed “Since like a wild reindeer I became for thee” and “Since I became for thee like thy quarry” | "“Since like a wild reindeer I became for thee” (Čeˊñet- / ɪm ɪlveˊnu ineˊlhɪiᵋ)" Chukchee request formula |
| Čeˊñet-ɪm | ckt | proposed |  |  | the first word of the requests to be killed “Since like a wild reindeer I became for thee” and “Since I became for thee like thy quarry” | "expression is used chiefly in folk-tales" in the Chukchee chapter; unmarked native formula |
| g̣ɪˊnnɪku | ckt | proposed |  |  | a word of the request to be killed “Since I became for thee like thy quarry”, used chiefly in folk-tales | "These formulas are used by warriors" in the Chukchee chapter; unmarked native formula |
| G̣ɪˊnniku | ckt | proposed |  |  | the first word of the request to be killed “Like thy quarry treat me” | "Like thy quarry treat / me" (G̣ɪˊnniku; unmarked native formula |
| qineˊlhɪiᵋ | ckt | proposed |  |  | the second word of the request to be killed “Like thy quarry treat me” | "Like thy quarry treat / me" (G̣ɪˊnniku qineˊlhɪiᵋ); unmarked native formula |
| Aiˊg̣ɪnto | ckt | proposed |  |  | a man’s name: in a Chukchee tale, a father who asks to be killed because his son has been stolen | "the tale of Aiˊg̣ɪnto"; Chukchee tale hero, unmarked |
| Êmñoˊl-tɵˊmg̣ɪn | ckt | proposed |  | spleen-companion | one who helps to while away time and drive off dulness; a term applied to guests, tobacco, etc. | "Êmñoˊl-tɵˊmg̣ɪn (literally, “spleen-companion”)"; unmarked native term |
| ᴇlɪˊhɪkɪ | ckt | proposed |  |  | a man’s name: a Chukchee who asked to be killed, in an account told by Aiñanwaˊt | "One ᴇlɪˊhɪkɪ had taken a great quantity of goods"; Chukchee man told by Aiñanwaˊt, unmarked |
| Rultuˊwg̣i | ckt | proposed |  |  | a man’s name: the brother of ᴇlɪˊhɪkɪ in one account; in another story, an old wanderer made to herd reindeer | "His brother was Rultuˊwg̣i"; brother of the Chukchee ᴇlɪˊhɪkɪ, unmarked |
| Uˊnkuul | evn | proposed |  |  | a man’s name: a Tungus, the marriage-companion of ᴇlɪˊhɪkɪ | "the tent of Uˊnkuul, a Tungus"; name follows the people the book places its bearer with |
| čipčiˊñɪlet | ckt | proposed |  | greedy fuss | the reindeer-breeders’ name for the time at the end of spring when the reindeer like to scatter | "The reindeer- / breeders call this time ‘greedy fuss’ (čipčiˊñɪlet)"; unmarked reindeer-breeder term |
| uwiˊk-ɪpčɪˊtkuk | ckt | proposed |  | with full-grown body |  | "each Reindeer Chukchee, when he feels himself to be “with / full-grown body” (uwiˊk-ɪpčɪˊtkuk)" |
| tŭmñeˊ-leiˊvulɪn | ckt | proposed |  | good-for-nothing |  | "a good-for-nothing (tŭmñeˊ-leiˊvulɪn)"; unmarked native term in Chukchee chapter |
| totaiñoˊrkɪn | ckt | proposed |  | thou acquirest the swelling on the membrum virile |  | "expressed in the Chukchee language by a special verb, totaiñoˊrkɪn" |
| Tɪnpuˊurg̣ɪn | ckt | proposed |  |  | a man’s name: a Chukchee whose autobiographical narrative the author published | "an autobiographical narrative by a Chukchee, Tɪnpuˊurg̣ɪn" |
| Aiˊhɪnto | ckt | proposed |  |  | a man’s name: the master of a camp in Tɪnpuˊurg̣ɪn’s narrative | "[the master of the camp]" in the Chukchee narrative by Tɪnpuˊurg̣ɪn; unmarked Chukchee name |
| ñaw | ckt | proposed |  | woman | a combining form of ñeˊus˙qät (“woman”), used in compounds | "in combination, also -ñew, -ñaw, -ñe, -ña" of the word ñeˊus˙qät, "the Chukchee language" context |
| Yaˊnřa-ñaw | ckt | proposed |  | separate woman | any woman who for the time being has no husband: a girl, a widow or a divorced woman | "Yaˊnřa-ñaw (“separate woman”) is used for any woman"; unmarked native term |
| ayaaˊkᴇlên | ckt | proposed |  |  | in the phrase yep ayaaˊkᴇlên (“not yet put in use”), a paraphrase for “chastity” | "yep ayaaˊkᴇlên (“not yet / put in use”)"; unmarked paraphrase for Chukchee "chastity" |
| ɪnaˊn-tam-vaˊɪrg̣ɪn | ckt | proposed |  | Best thing (in the world) | said by the Chukchee of sexual life | "characteristic of the Chukchee, both male and female"; "Best thing (in the / world)” (ɪnaˊn-tam-vaˊɪrg̣ɪn)" |
| Aˊñqalo | ckt | proposed |  |  | a man’s name in a Chukchee tale, which tells of the beauty of his wife | "In a tale about Aˊñqalo’s wife"; Chukchee tale name, unmarked |
| Añqalo | ckt | proposed | Aˊñqalo |  |  | "young woman, Añqalo’s wife’s daughter"; Chukchee tale name, unmarked |
| viˊn˙ | ckt | proposed |  |  |  | "The language has a special term for illegitimate, illegal love, viˊn˙- / vɪtkurkɪn"; unmarked native term |
| vɪtkurkɪn | ckt | proposed |  |  |  | "illegitimate, illegal love, viˊn˙- / vɪtkurkɪn (“Thou keepest up a clandestine love”)" |
| viˊn˙vᴇ | ckt | proposed |  | clandestinely |  | "derived from the adverb / viˊn˙vᴇ (“clandestinely”)" |
| Ataˊto | ckt | proposed |  |  | a man’s name: a Chukchee with a camp on the Dry Anui River; also a Chukchee acquaintance of the missionary Argentov | "in the camp of a Chukchee named Ataˊto" |
| Attowaˊk | ckt | proposed |  |  | a man’s name: the eldest son of Ataˊto | "Attowaˊk, the eldest son of Ataˊto", a Chukchee |
| Qerg̣uˊwg̣i | ckt | proposed |  |  | a man’s name: a lame Chukchee herd-owner on the river Omolon | "the camp of Qerg̣uˊwg̣i the Lame, on the river Omolon"; unmarked Chukchee camp owner |
| Keuteˊhɪn | ckt | proposed |  |  | a man’s name: a poor neighbor in Qerg̣uˊwg̣i’s camp, whose daughter Qerg̣uˊwg̣i made his second wife | "Keuteˊhɪn by name" among the poor neighbors of the Chukchee Qerg̣uˊwg̣i; unmarked |
| tot-tɵmg̣aˊt-taˊg̣nêpŭ | ckt | proposed |  | from the time of the first creation |  | "in several tales “from the / time of the first creation” (tot-tɵmg̣aˊt-taˊg̣nêpŭ)"; unmarked in Chukchee chapter |
| ñaund˙oˊurg̣ɪn | ckt | proposed |  | for wife herdsman being; | the custom of serving as herdsman to the future father-in-law in payment for the bride | "Serving for a Wife. — The usual method of getting a bride is the so- / called ñaund˙oˊurg̣ɪn"; unmarked Chukchee custom |
| Yeˊtɪläqäi | ckt | proposed |  |  | a man’s name: a Chukchee on the Wolverene River who lived with his minor son’s wife | "one Yeˊtɪläqäi was living with the wife of his minor son"; Wolverene River man, unmarked |
| Atkaiˊñau | ckt | proposed |  |  | a man’s name: the minor son of Yeˊtɪläqäi | "his minor son Atkaiˊñau"; son of the unmarked Yeˊtɪläqäi |
| ɪntaˊɪrɪnkên | ckt | proposed |  | [of the] daughter-in-law [a] fond [one] | a nickname given to Yeˊtɪläqäi, who lived with his son’s wife | "gave him a nick-name, ɪntaˊɪrɪnkên (“[of the] daughter-in-law [a] fond [one]”)" |
| Attɪhɪˊtkɪ | ckt | proposed |  |  | a name in a Chukchee tale, “the tale of Attɪhɪˊtkɪ and his companions”, about tasks set to suitors | "In the tale of Attɪhɪˊtkɪ and his companions"; Chukchee tale hero, unmarked |
| ñeweˊwg̣irkɪn | ckt | proposed |  | thou askest for a wife |  | "the verb ñeweˊwg̣irkɪn (“thou askest for a wife”)"; unmarked native verb |
| vaˊta | ckt | proposed |  |  | in vaˊta iˊtɪlɪn (“continuous dweller”), the Chukchee term for an adopted son-in-law | "is called by the Chukchee vaˊta iˊtɪlɪn / (“continuous dweller”)" |
| iˊtɪlɪn | ckt | proposed |  |  | in vaˊta iˊtɪlɪn (“continuous dweller”), the Chukchee term for an adopted son-in-law | "is called by the Chukchee vaˊta iˊtɪlɪn / (“continuous dweller”)" |
| ñaung̣ɪnteweˊerkɪn | ckt | proposed |  | thou ravishest a woman |  | "There exists a special term for the ravishing / of women, ñaung̣ɪnteweˊerkɪn"; unmarked in Chukchee chapter |
| ᴇˊttɪhɪn | ckt | proposed |  |  | a man’s name: a rich reindeer-breeder of the western Kolyma tundra and a “chief of the clan” | "one ᴇˊttɪhɪn, a rich reindeer- / breeder and a “chief of the clan” chosen by the Russians" on the Kolyma tundra; unmarked |
| Kɪˊmɪlhɪn | ckt | proposed |  |  | a man’s name: the father of a girl whom ᴇˊttɪhɪn carried off as his second wife | "from the camp of her father, / Kɪˊmɪlhɪn"; father of the girl ravished by the Chukchee ᴇˊttɪhɪn, unmarked |
| Nɪmeˊleu | ckt | proposed |  |  | in the address to the hearth at the marriage-rite, Nɪmeˊleu qatvaˊrkɪn (“Be well!”) | "“Nɪmeˊleu qatvaˊrkɪn!” (“Be well!”)"; Chukchee marriage rite, unmarked |
| qatvaˊrkɪn | ckt | proposed |  |  | in the address to the hearth at the marriage-rite, Nɪmeˊleu qatvaˊrkɪn (“Be well!”) | "“Nɪmeˊleu qatvaˊrkɪn!” (“Be well!”)"; Chukchee marriage rite, unmarked |
| alarantoˊurg̣ɪn | ckt | proposed |  | a journey out of loneliness | the second marriage-rite, when the couple visit the camp of the bride’s father | "a second marriage-rite / takes place (alarantoˊurg̣ɪn, “a journey out of loneliness”)" |
| riˊnkur | ckt | proposed |  |  | the present of driving-reindeer that a bride takes to her parents on her first visit after the marriage | "This gift is called riˊnkur; but the Chukchee insist that it is / a present" |
| g̣iˊʟi-qäiˊut | ckt | proposed |  | lustful calves | reindeer calves tame enough for harness, “lustful” for urine | "“lustful / calves” (g̣iˊʟi-qäiˊut)" in a passage on "the Chukchee"; unmarked |
| kɪrñeˊ-tuˊmg̣ɪt | ckt | proposed |  | male-buck companions | blood relatives in the male line | "blood relatives in the male line (kɪrñeˊ-tuˊmg̣ɪt, / “male-buck companions”)"; unmarked native term |
| Luᵋˊren | ckt | proposed |  |  | a Chukchee village on the Pacific shore north of Indian Point; in tales, a seashore country of the time of the first creation | "A Chukchee village Luᵋˊren exists on the Pacific shore" |
| Meˊwet | ckt | proposed |  |  | a man’s name: a Chukchee from the Dry Anui | "Meˊwet, a man from the Dry Anui"; unmarked Chukchee man |
| ᴇttɪˊhɪn | ckt | proposed | ᴇˊttɪhɪn |  |  | Chukchee reindeer-breeder: "Many rich reindeer-breeders who have two or more herds" |
| Mêwêˊtirg̣ɪn | ckt | proposed |  |  | a man’s name: a Chukchee on the Dry Anui River who once had seven wives | "The Chukchee Mêwêˊtirg̣ɪn, on the Dry Anui River" |
| Nomg̣aˊʟê | ckt | proposed |  |  | a man’s name: a Chukchee on the Dry Anui River with three wives and fourteen children | "The Chukchee Nomg̣aˊʟê, on the same river" |
| Tomg̣anêˊntɪñ | ckt | proposed |  |  | a man’s name: a poor Chukchee on the Dry Anui River who for a time had four wives | "rather poor Chukchee, Tomg̣anêˊntɪñ, who also lived on the same river" |
| Kičeˊtun | ckt | proposed |  |  | a village in a Chukchee tale | village in a Chukchee tale, unmarked: "the wife from the Kičeˊtun / village" |
| čuᵋ-tuˊmg̣ɪt | ckt | proposed |  | looking [on each other] companions |  | Chukchee group-marriage term: "čuᵋ-tuˊmg̣ɪt, “looking [on each other] companions”" |
| Muʟuˊwg̣i | ckt | proposed |  |  | a name in a Chukchee tale, “the tale about the son of Muʟuˊwg̣i” | name in a Chukchee tale, unmarked: "the tale about the son of Muʟuˊwg̣i" |
| kin-ĭ-g’un | ipk | proposed |  |  | what two American Eskimo men call each other after agreeing to be bond-fellows and share wives | Nelson on the American Eskimo: "Group-marriage of a similar form exists also among the American Eskimo" and "term each other kin-ĭ-g’un" |
| nulĭ-u’-yûk | ipk | proposed |  |  | among American Eskimo, a man’s term for his bond-fellow’s wife | Nelson on the American Eskimo: "each terms / the other one’s wife nulĭ-u’-yûk" |
| ɪnnaˊlêk | ckt | proposed |  | friends |  | "The Chukchee call such trade- / acquaintances ɪnnaˊlêk" |
| Imɪloˊ | ckt | proposed |  |  | in the sentence Imɪloˊ reˊmkɪn raˊlɵ g̣eneˊʟ̣in (“the entire people become a mixture”) | "The Chukchee said to me" the phrase "Imɪloˊ reˊmkɪn" |
| raˊlɵ | ckt | proposed |  |  | in the sentence Imɪloˊ reˊmkɪn raˊlɵ g̣eneˊʟ̣in (“the entire people become a mixture”) | "The Chukchee said to me" the phrase "raˊlɵ g̣eneˊʟ̣in" |
| g̣eneˊʟ̣in | ckt | proposed |  |  | in the sentence Imɪloˊ reˊmkɪn raˊlɵ g̣eneˊʟ̣in (“the entire people become a mixture”) | "repeated by the Chukchee all over their territory"; the phrase "raˊlɵ g̣eneˊʟ̣in, “the entire people become a mixture”" |
| Tŭmñ-aˊlvalag̣ | ckt | proposed |  | It makes no difference |  | Maritime Chukchee answer: "Tŭmñ-aˊlvalag̣” (“It makes no difference”)" |
| Kuˊvar | ypk | proposed |  |  | a man’s name: a rich Eskimo trader from the village of Uñiˊsak at Indian Point | "a / rich Eskimo trader, Kuˊvar, from the village of Uñiˊsak"; name follows the people the book places him with |
| eˊrmečɪn | ckt | proposed |  | “the strongest one” … “the strong man,” “the warrior,” “the influential man,” “the violent man,” “the robber.” | also a title of the master of a camp | "the word “eˊrmečɪn” was mentioned in the previous / chapter"; "Reindeer Chukchee eˊrmečɪn" |
| aᵋttooraˊlɪn | ckt | proposed |  | one of the front house |  | Chukchee camp term: "one of the front house"; "aᵋttooraˊlɪn (“one of the front house”)" |
| nɪm-tuˊmg̣ɪn | ckt | proposed |  | “camp-companion,” “camp-neighbor” |  | "The inhabitants of the other tents are called nɪm-tuˊmg̣ɪt" |
| yaarraˊlɪn | ckt | proposed |  | that of the rear house |  | Chukchee camp term: "yaarraˊlɪn (“that of the rear house”)" |
| Aunraˊlɪn | ckt | proposed | aunraˊlɪn |  |  | "Aunraˊlɪn generally means “master”" in the Chukchee camp chapter |
| poiaˊačên | ckt | proposed |  | sacrificing-place behind the tent |  | "according to the Chukchee fashion, with face turned toward the sacrifi- / cing-place behind the tent² (poiaˊačên)" |
| kɪt-poiaˊačê-g̣g̣êt | ckt | proposed |  | quite straight to the poiaˊačên | said of two houses with a common fire, placed toward the sacrificing-place behind the tent (poiaˊačên) | "the Chukchee take care that the entrance of one house"; "kɪt-poiaˊačê-g̣g̣êt" |
| čŭmñaˊ-pêraˊlɪn | ckt | proposed |  | buck-similar |  | Chukchee camp term: "čŭmñaˊ-pêraˊlɪn (i. e., “buck-similar”)" |
| Yeˊtti | ckt | proposed |  | You came? | a usual greeting when a man enters the sleeping-room | "are the usual greetings of the Chukchee" |
| Tiyeˊttyäᵋq | ckt | proposed |  | I came! | the answer to the greeting on entering the sleeping-room | "are the usual greetings of the Chukchee" |
| Meˊñin | ckt | proposed |  | Who (are you)? |  | greeting exchange in a Chukchee sleeping-room: "“Meˊñin?” — “Êloˊ, g̣ŭm!”" |
| Êloˊ | ckt | proposed |  | No |  | greeting exchange in a Chukchee sleeping-room: "“Meˊñin?” — “Êloˊ, g̣ŭm!”" |
| g̣ŭm | ckt | proposed |  | (it is) I |  | greeting exchange in a Chukchee sleeping-room: "“Êloˊ, g̣ŭm!”" |
| toroˊma | ckt | proposed |  | Your health | a greeting used with the Russians: the Russian здорово adapted to Chukchee phonetics | "the Russian greeting здорово (“Your health”), changed / according to the necessities of Chukchee phonetics" |
| Eiñeˊwg̣i | ckt | proposed |  |  | a man’s name: a camp master with whom the young herdsman of a Chukchee’s own narrative stayed | name in a Chukchee narrative, unmarked: "I went to Eiñeˊwg̣i’s" |
| ɵtiˊlhɪn | ckt | proposed |  |  | a man’s name: an uncle of the young herdsman who tells the story | name in a Chukchee narrative, unmarked: "ɵtiˊlhɪn by name" |
| Peˊñelqut | ckt | proposed |  |  | a man’s name: an uncle, once removed, of the young herdsman who tells the story | name in a Chukchee narrative, unmarked: "I went to Peˊñelqut’s" |
| g̣ŭpɪˊlɪn | ckt | proposed |  | working one |  | Chukchee camp term: "g̣ŭpɪˊlɪn, which means simply “working one,”" |
| čawčuwaˊ-aᵋmɵˊlɪn | ckt | proposed |  |  | a term for a camp assistant: its first part means “Reindeer Chukchee” or “rich in reindeer,” its second “weak, dependent, subordinate,” with a tinge of blame | "A third word in usage is čawčuwaˊ-aᵋmɵˊlɪn"; "Reindeer Chukchee" |
| äᵋmuˊlɪn | ckt | proposed |  | “weak one,” “weakling,” | a term for a male slave, used contemptuously and as an invective; also a proper name | "The word äᵋmuˊlɪn by itself, when applied to / a man" among the Reindeer Chukchee |
| čiq | ckt | proposed |  | utmost |  | "With another preceding word, čiq, / which means “utmost,”" |
| čiq-äᵋmuˊlɪn | ckt | proposed |  | “very weak,” “good for nothing,” |  | "čiq-äᵋmuˊlɪn signifies “very weak,” “good for nothing,”" |
| Äᵋmuˊlɪn | ckt | proposed | äᵋmuˊlɪn |  |  | "used / also as a proper name, which is sometimes met with among the Chukchee" |
| vinreˊtelɪn | ckt | proposed |  | assistant |  | "The words vɪˊyolɪn, vinreˊtelɪn, vinreˊt-tuˊmg̣ɪn, all signify “assistant”" in the Reindeer Chukchee camp |
| g̣ɪnaˊn | ckt | proposed |  | yourself |  | reindeer-marking formula in the Chukchee camp: "g̣ɪnaˊn (“yourself”)" |
| Taˊto | ckt | proposed |  |  | a man’s name: an assistant for fifteen years in a camp on the Dry Anui River | Chukchee assistant: "Taˊto, who lived as an assistant in the camp of" |
| Qeˊñu-kêˊʟaᵋn | ckt | proposed |  |  | a man’s name: a rich reindeer-breeder of the Dry Anui River | "a / rich reindeer-breeder of that country" on the Dry Anui River |
| Qeˊnu-kêˊʟaᵋn | ckt | proposed | Qeˊñu-kêˊʟaᵋn |  |  | "he could have left Qeˊnu-kêˊʟaᵋn and formed / a separate camp" |
| Čaˊnla | ckt | proposed |  |  | a man’s name: a Chukchee on the Wolverene River; also a wrestler of the Chukchee village Valkaˊʟ̣ên | Chukchee on the Wolverene River: "I know a case on the Wolverene River where one Čaˊnla married the" ; "the Chukchee village Valkaˊʟ̣ên" |
| Kaˊg̣no | ckt | proposed |  |  | a man’s name: a former assistant on the Oloi River who became a rich reindeer-owner | "I may name Kaˊg̣no, Rɪkoˊq-Aiˊwan" |
| Rɪkoˊq-Aiˊwan | ckt | proposed |  |  | a man’s name: a former assistant on the Oloi River who became a rich reindeer-owner | a reindeer-owner "on the Oloi River" in the Chukchee camp chapter: "Kaˊg̣no, Rɪkoˊq-Aiˊwan, and several others" |
| Araˊro | ckt | proposed |  |  | a man’s name: a very rich reindeer-breeder of the western tundra, a descendant of captive slaves by his own account | "Araˊro of the" ; "Thus Araˊro has Tungus / assistants" so he is not Tungus himself |
| Amraˊwkurg̣ɪn | ckt | proposed |  |  | a man’s name: the head of a very rich reindeer-breeding family in Maydell’s time, treated by the Russians as chief of the Chukchee | Chukchee chief: "in Maydell’s time, was Amraˊwkurg̣ɪn" of "the richest reindeer-breeding families" |
| tŭmñeˊ-leiˊwulɪt | ckt | proposed |  | “idle wanderers,” “tramps” |  | "The people call them “tŭmñeˊ-leiˊwulɪt”" in the Chukchee camp |
| G̣inuˊqäi | ckt | proposed |  |  | a man’s name: the master of a camp in a story told by an acquaintance of the author | "in the camp of G̣inuˊqäi" |
| Tatk-Omruˊwg̣ê | ckt | proposed |  |  | a man’s name: G̣inuˊqäi’s older brother, a violent and very rich reindeer-breeder who later became poor | his brother, a Chukchee wanderer: "His older brother, Tatk-Omruˊwg̣ê" |
| Umekeˊt-wuiˊwun | ckt | proposed |  | Gathering Town, |  | "the name the Chukchee give to Nishne-Kolymsk" |
| Ruˊltɪ | ckt | proposed |  |  | a person’s name: a guest at G̣inuˊqäi’s camp in the same story | "many guests, — Vaaˊlɪrg̣ɪn, Ruˊltɪ" |
| Êˊɪlhɪn | ckt | proposed |  |  | a person’s name: a guest at G̣inuˊqäi’s camp in the same story | "Ruˊltɪ, Êˊɪlhɪn, Rultuˊwg̣i with his wife" |
| Añqaˊñña | ckt | proposed |  |  | a woman’s name: the wife of the pauper Ranaˊwkurg̣ɪn | wife of a Chukchee pauper: "his / wife Añqaˊñña" |
| Yaqaˊq | ckt | proposed |  |  | a man’s name: an old “idle wanderer” who lived among the camps of his eight brothers | Chukchee "idle-wanderer": "Another “idle-wanderer,” Yaqaˊq, was already an old man" |
| Eleˊpqäi | ckt | proposed |  |  | a man’s name: a wanderer who went afoot among the camps, of remarkable endurance | Chukchee wanderer: "Another man, Eleˊpqäi by name, wandered afoot among the camps" |
| nɪm-takaˊčhɪn | ckt | proposed |  | neighboring camp |  | Chukchee social term: "It is called / nɪm-takaˊčhɪn" |
| Nɪm | ckt | proposed |  |  | the root of the noun nɪˊmnɪm (“camp”), seen in nɪm-takaˊčhɪn (“neighboring camp”) | "Nɪm is the root of the noun nɪˊmnɪm" in the discussion of Chukchee phonetics |
| Takaˊčhɪn | ckt | proposed |  | camp |  | "č and l, in Chukchee phonetics, often replace each other"; in the Chukchee term |
| aᵋttooraˊn | ckt | proposed |  | front house |  | Maritime Chukchee village: "the front house (aᵋttooraˊn, “front house;”" |
| aˊrmačɪ-raˊn | ckt | proposed |  | the house of the strongest one | the Maritime Chukchee term for the front house of a village | "the maritime term for the front house, aˊrmačɪ-raˊn" of the Maritime Chukchee village |
| aˊrmačɪ-raˊlɪn | ckt | proposed |  | that of the house of the strongest | the title of the master of the front house in a Maritime Chukchee village | Maritime Chukchee village: "or aˊrmačɪ-raˊlɪn (“that of the house of / the strongest”)" |
| aᵋttwaˊt-yɪrɪn | ckt | proposed |  | boatful | a boat’s crew, the social unit of the Maritime sea-hunters | "social unit of the Maritime people": "the so-called “boatful” (aᵋttwaˊt-yɪrɪn)" |
| äᵋttw-eˊrmečɪn | ckt | proposed |  | boat-master |  | Maritime Chukchee boat's crew: "“boat-master” / (äᵋttw-eˊrmečɪn)" |
| Iñeˊen | ckt | proposed |  |  | a village with boat-crews, mentioned in the account of the Maritime Chukchee | village of the Maritime Chukchee chapter: "in the village of Iñeˊen, in the last epidemic of measles" |
| umiaˊlik | ypk ipk | proposed |  | master of the boat |  | "exist also among / the Asiatic Eskimo. The master of the boat is called umiaˊlik" and "used on the whole / Arctic coast of America" |
| uˊmiak | ypk | proposed |  | boat |  | Asiatic Eskimo term: "called umiaˊlik (from uˊmiak, / “boat”)" |
| tiˊnqäl | ckt | proposed |  | whalebone-sides | the two equal parts into which the whalebone of a whale is divided among the boats | Maritime Chukchee whale division: "“whalebone-sides” (tiˊnqäl)" |
| Mɪˊs˙qän | ckt | proposed |  |  | a village of three houses on the route from Indian Point to the mouth of the Anadyr | Chukchee village: "the inhabitants of the village / Mɪˊs˙qän" on the Anadyr route |
| Tŭmg̣änêˊntɪ | ckt | proposed |  |  | a man’s name: a strong man of Maritime origin, an acquaintance of the author on the Kolyma | "Tŭmg̣änêˊntɪ by name. He / was of Maritime origin" |
| Čêpaˊt | ckt | proposed |  |  | a man’s name: a trader of Maritime origin, one of the Kavraˊlɪn traders | "the Maritime trader Čêpaˊt" |
| Qančiuˊ | ckt | proposed |  |  | a man’s name: Čêpaˊt’s brother, a Kavraˊlɪn trader | "two brothers, Čêpaˊt and Qančiuˊ" |
| Akɪmluˊkê | ckt | proposed |  |  | a man’s name: a reindeer-breeder from the Wolverene River, of the “strong man” type | Chukchee reindeer-breeder: "Akɪmluˊkê, from the Wolverene River, was also a reindeer-breeder" |
| Amonaiˊhɪn | ckt | proposed |  |  | a man’s name: an assistant who killed his master, in a story from the Chaun country | Chukchee tale character: "This man, Amonaiˊhɪn by name" an assistant in a reindeer-breeder's camp |
| äqälileˊtkɪn | ckt | proposed |  |  | the first word of äqälileˊtkɪn pɪˊñɪltê (“[from those who led] war tidings”), the Chukchee name for tales of past wars | Chukchee folk-story division: "äqälileˊtkɪn pɪˊñɪltê (“[from those who led] war tidings”)" |
| čiˊčɪn | ckt | proposed |  | looking one | a name for the tern, held to be a sentinel of the Chukchee tribe | "sentinel of the Chukchee tribe (čiˊčɪn, “looking one”)" |
| Lauˊtɪ-lɪwaˊlɪn | ckt | proposed |  | head-nodder | the chief war hero of the tales, who signals the attack by a nod | Chukchee war hero: "His name is Lauˊtɪ-lɪwaˊlɪn, which means “head-nodder.”" |
| Eᵋleˊnnut | ckt | proposed |  |  | a man’s name: a war hero of the tales, Head-Nodder’s assistant | "His companions are Eᵋleˊnnut and Aiñaˊɪrg̣ɪn" |
| čêˊčhɪ-vaˊlɪn | ckt | proposed |  |  | the first word of the phrase “(in-the)-armpit-being-little-bird,” meaning an assistant, in a war tale | Chukchee tale: "[čêˊčhɪ-vaˊlɪn pĭčêˊ- / kalhɪn]?” (i. e., “who will be my assistant?”)" |
| Čɪˊmkɪl | ckt | proposed |  |  | a man’s name: a young war hero of the tales, of modest disposition | "belongs young Čɪˊmkɪl" |
| Nankačhaˊt | ckt | proposed |  |  | a man’s name: a big, heavy warrior of the tales | "Of other warriors should be mentioned Nankačhaˊt" |
| Omvaˊan | ckt | proposed |  |  | a river in a Chukchee war tale, where the warrior Nankačhaˊt lies across the ice | "on the Omvaˊan River" |
| Aᵋttɪmlu | ckt | proposed |  | bony face. | the name of a strong man in a Chukchee tale | Chukchee tale: "the strong man Aᵋttɪmlu or Aᵋmluᵋ, which / means “bony face.”" |
| Aᵋmluᵋ | ckt | proposed | Aᵋttɪmlu |  |  | Chukchee tale: "Aᵋttɪmlu or Aᵋmluᵋ, which / means “bony face.”" |
| Yɪrkɪtowaˊʟaᵋn | ckt | proposed |  | having soft buttocks. | a man’s name in a Chukchee tale: the brother of Head-Nodder | Chukchee tale: "His brother’s name was Yɪrkɪtowaˊʟaᵋn; / i.e., ‘having soft buttocks.’" |
| Temeˊereč | ckt | proposed |  |  | a man’s name: an orphaned young hero of a Chukchee tale | Chukchee war hero: "Temeˊereč, or, in diminutive form, Temeereˊčeqäi, is a young man" |
| Temeereˊčeqäi | ckt | proposed | Temeˊereč |  |  | Chukchee war hero: "Temeˊereč, or, in diminutive form, Temeereˊčeqäi" |
| Êˊɪrg̣ɪn | ckt | proposed |  |  | a man’s name: a young archer, a hero of a Chukchee tale | Chukchee war hero: "Another hero, Êˊɪrg̣ɪn, is also described as a young archer" |
| wuiˊwun | ckt | proposed |  | fortresses | a stronghold of the Taˊn˙ñɪt in Chukchee tales; the term is used at present for single block-houses and Russian block-house villages | "certain fortresses (wuiˊwun, pl. wuiˊwut, a term used / at present for single block-houses" in the Chukchee tales |
| wuiˊwut | ckt | proposed |  | fortresses | the plural of wuiˊwun | "(wuiˊwun, pl. wuiˊwut, a term used / at present for single block-houses" in the Chukchee tales |
| mêˊlhɪ | ckt | proposed |  | fire-tool | an adjective sometimes added to Taˊn˙ñɪt where it means the Cossacks | "are also called Taˊn˙ñɪt. / The adjective mêˊlhɪ (“fire-tool”)" |
| qaˊčak | ckt | proposed |  | cossack |  | "Among the Anadyr / people the name qaˊčak (“cossack”)" |
| Qačauˊmêl | ckt | proposed |  | “cossack-like” … “badly, cruelly.” |  | "Qačauˊmêl (“cossack-like”) / means also" |
| Yɪˊnkɪ-ñeˊut | ckt | proposed |  |  | a girl’s name in a Chukchee tale of dogs who became the Russians | "There was a small girl Yɪˊnkɪ-ñeˊut by name" |
| Aqä-teiˊññɪlin | ckt | proposed |  | cruelly-murdering | an additional name given to Yäkuˊnnin (Major Pavlutsky) in Chukchee tales | "Aqä-teiˊññɪlin Yäkuˊnnin"; a name in a Chukchee tale: "He wanted to exterminate the whole Chukchee people" |
| Maˊnê | ckt | proposed |  |  | a man’s name: a Reindeer Chukchee of a tale from the middle Anadyr who captured a Russian ship | "two Reindeer Chukchee brothers, Maˊnê and Manaˊqtun" |
| Manaˊqtun | ckt | proposed |  |  | a man’s name: the brother of Maˊnê, taken captive by the Russians in a Chukchee tale | "two Reindeer Chukchee brothers, Maˊnê and Manaˊqtun" |
| Čawčuwaˊt | ckt ypk | proposed |  | Reindeer men … “Reindeer tribe” | one side in tales of the Eskimo wars, usually understood as the Chukchee; the Asiatic Eskimo also call themselves so | "These are the Reindeer men / (Čawčuwaˊt, or Čaˊwču)"; "call themselves “Reindeer tribe” / (Čawčuwaˊt)" of the Asiatic Eskimo |
| Čaˊwču | ckt kpy | ratified | čauˊču |  |  | "the Reindeer men / (Čawčuwaˊt, or Čaˊwču)"; "Usually under the first name are understood the Chukchee"; as Čauˊču: the Reindeer Chukchee and Reindeer Koryak both call themselves so, two languages (the editor, 2026-12-23) |
| wotênqa | ckt | proposed |  |  | part of the phrase wotênqa tkênat, “those of this side”, one side in tales of the Eskimo wars | "“those of this side” (wotênqa / tkênat)"; Chukchee tradition of the Eskimo wars |
| tkênat | ckt | proposed |  |  | part of the phrase wotênqa tkênat, “those of this side”, one side in tales of the Eskimo wars | "“those of this side” (wotênqa / tkênat)"; Chukchee tradition of the Eskimo wars |
| ᴇn˙keˊkinet | ckt | proposed |  | those of that side |  | "“those of that side” (ᴇn˙keˊkinet)"; Chukchee tradition of the Eskimo wars |
| Veˊemɪlɪt | ckt | proposed | veˊemɪlɪt |  |  | "the Chukchee / tales contain nothing about the Veˊemɪlɪt (“river-settlers”), the name used for / the Yukaghir" |
| Yeˊlkelɪt | ckt | proposed |  |  | a group of Reindeer Chukchee on the Upper Anadyr and the White River, generally spoken of as “bad” people | "the so-called / Yeˊlkelɪt of the Upper Anadyr River"; Reindeer Chukchee branch |
| Aivaˊʟaᵋt | ckt | proposed | aivaˊʟaᵋt |  |  | "the easterners (“those coming windward,” aivaˊʟaᵋt)"; Chukchee tale "On the way they visited the Aivaˊʟaᵋt" |
| Taˊve | ckt | proposed |  |  | a man’s name: a strong man among the Easterners in a Chukchee tale | a character in a Chukchee tale: "Across / the water-hole stands Taˊve with wide-spread legs" |
| puˊrel | ckt | proposed |  | male slave |  | "The term for a male slave was puˊrel"; Chukchee slaves |
| ñaˊučhɪn | ckt | proposed |  | female slave … “the slave-woman” |  | "for a female slave / ñaˊučhɪn"; Chukchee slaves |
| Vɪˊyolɪn | ckt | proposed | vɪˊyolɪn |  |  | "Vɪˊyolɪn signifies “assistant,”" |
| G̣ŭpɪˊlɪn | ckt | proposed | g̣ŭpɪˊlɪn |  |  | "G̣ŭpɪˊlɪn signifies “a working-man,”" |
| poraˊlčɪñɪn | ckt | proposed |  | piece of a slave | a taunt at people who declared themselves descendants of captive slaves | "called / them poraˊlčɪñɪn (“piece of a slave”)" |
| Valqaˊʟên | ckt | proposed |  |  | a Chukchee village | "I was told in the village of Valqaˊʟên"; a Chukchee village |
| Peˊqul | ckt | proposed |  |  | a man’s name: a man of Maritime origin who exacted ransom for his killed cousin | "Peˊqul, a man of Maritime origin"; a Maritime Chukchee |
| kɪˊtkaw | ckt | proposed |  | ransom |  | "by / way of ransom (kɪˊtkaw)"; Chukchee law |
| akauˊka-vaˊɪrg̣ɪn | ckt | proposed |  | “inconvenient substances,” … trouble, trespass, crime |  | "the / usual Chukchee expression for trouble, trespass, crime" |
| am-yêrkêˊtɪ | ckt | proposed |  | for the softness | said of how the old men spoke in a council on a quarrel | "The old men spoke “for the softness” (am-yêrkêˊtɪ)"; Chukchee family council |
| nuučveˊerkɪnet | ckt | proposed |  | Let them [have a little] play | what the old men of a council said when the parties would not agree, before an armed encounter | "“Let them [have a little] play” / (nuučveˊerkɪnet)"; Chukchee family council |
| taiñ | ckt | proposed |  |  | a root with derivatives used of crime, expressing only a religious trespass and the “bad luck” that results | "The Chukchee have no other general term covering the concept “crime.” Two roots, taiñ and qäs˙m" |
| qäs˙m | ckt | proposed |  |  | a root with derivatives used of crime, expressing only a religious trespass and the “bad luck” that results | "The Chukchee have no other general term covering the concept “crime.” Two roots, taiñ and qäs˙m" |
| nɪtaˊɪnqên | ckt | proposed |  | bringing bad luck. |  | "The Chukchee have no other general term"; "the adjective nɪtaˊɪnqên / means “bringing bad luck.”" |
| nɪkɪˊntaqên | ckt | proposed |  | “bringing good luck,” “favorable” |  | "The opposite of it is nɪkɪˊntaqên (“bringing good luck,” “favorable”)"; Chukchee footnote |
| qas˙muˊurg̣ɪn | ckt | proposed |  | bad luck | the kind that comes from the influence of the keˊlet (spirits) and the like | "The noun qas˙muˊurg̣ɪn means “bad luck”"; Chukchee footnote |
| činiˊtu | ckt | proposed |  |  | part of the phrase činiˊtu liˊg̣nin, “as one of their own he was treated”, a formula of customary law | "the Chukchee would even quote something like a / formula of customary law: “as one of their own he was treated” (činiˊtu liˊg̣nin)" |
| liˊg̣nin | ckt | proposed |  |  | part of the phrases činiˊtu liˊg̣nin and čičeˊtu liˊg̣nin, “as one of their own” and “as a kinsman he was treated” | "the Chukchee would even quote something like a / formula of customary law"; "(činiˊtu liˊg̣nin)" |
| čičeˊtu | ckt | proposed |  |  | part of the phrase čičeˊtu liˊg̣nin, “as a kinsman he was treated”, a formula of customary law | "the Chukchee would even quote something like a / formula of customary law"; "(čičeˊtu liˊg̣nin)" |
| Yäqqäiˊ | ckt | proposed |  |  | a word of the Chukchee saying “Is he destined to live on?”, quoted about murder within the family-group | "The Chukchee would add, “Is he destined to live on?" |
| yeˊg̣ | ckt | proposed |  |  | a word of the Chukchee saying “Is he destined to live on?”, quoted about murder within the family-group | "The Chukchee would add"; "(Yäqqäiˊ yeˊg̣ telelqäl?" |
| telelqäl | ckt | proposed |  |  | a word of the Chukchee saying “Is he destined to live on?”, quoted about murder within the family-group | "The Chukchee would add"; "yeˊg̣ telelqäl?" |
| ečveˊčä | ckt | proposed |  |  | a word of the Chukchee saying “All the same, he would be killed by a stranger”, quoted about murder within the family-group | "The Chukchee would add"; "ečveˊčä nɪˊnmɪnên" |
| nɪˊnmɪnên | ckt | proposed |  |  | a word of the Chukchee saying “All the same, he would be killed by a stranger”, quoted about murder within the family-group | "The Chukchee would add"; "ečveˊčä nɪˊnmɪnên" |
| Leivɪteˊhɪn | ckt | proposed |  |  | a man’s name: a Chukchee of the Oloi River country killed by his own kinsmen for his spiteful temper | "a Chukchee by the name of Leivɪteˊhɪn was killed by / his own kinsmen" |
| liˊñɪlɪn | ckt | proposed |  | blood-revenger … the avenger |  | "liˊñɪlɪn, “blood-revenger;”"; Chukchee law |
| liñɪleˊerkɪn | ckt | proposed |  | to seek blood-revenge |  | "liñɪleˊerkɪn, / “to seek blood-revenge”"; Chukchee law |
| liñ | ckt | proposed | Čin |  |  | "derived from the same root (liñ)"; "dear to the heart” / (liˊñliñkin)" among the Chukchee |
| eᵋˊtqi | ckt | proposed |  |  | a word of the phrase eᵋˊtqi tawêmɪn˙ñɪˊɪrg̣ɪn, rendered as a whole “bad one, a source of torment to the others”, said of a man killed by his own kin | "“bad / one, a source of torment to the others” (eᵋˊtqi tawêmɪn˙ñɪˊɪrg̣ɪn)"; Chukchee killing |
| tawêmɪn˙ñɪˊɪrg̣ɪn | ckt | proposed |  |  | a word of the phrase eᵋˊtqi tawêmɪn˙ñɪˊɪrg̣ɪn, rendered as a whole “bad one, a source of torment to the others”, said of a man killed by his own kin | "a source of torment to the others” (eᵋˊtqi tawêmɪn˙ñɪˊɪrg̣ɪn)"; Chukchee killing |
| Yaˊyaq | ckt | proposed |  |  | a man's name: a rich reindeer-breeder murdered by his nephews in the early 1890s | "a man of the Chukchee country, Yaˊyaq by name" |
| Qaˊvrêtto | ckt | proposed |  |  | a man's name: a Chukchee killed by his cousin in a quarrel | "a man / named Qaˊvrêtto was killed by his cousin"; Chukchee case |
| Eˊrrɪg̣-liˊi | ckt | proposed |  | their knowledge | a sentence of the reply to a murder within a family, freely “This is their own business” | "What is to be done? This is their own business” (Qailoˊ- / qɪm miˊñkri. Eˊrrɪg̣-liˊi" |
| yɪˊrkum-vaˊlɪn | ckt | proposed |  | a soft one |  | "The father was, as the Chukchee says, “a soft one” / (yɪˊrkum-vaˊlɪn)" |
| Qituˊwg̣i | ckt | proposed |  |  | a man's name: a rich reindeer-breeder on the western Kolyma tundra who murdered his wife | "a rich reindeer-breeder on / the western Kolyma tundra, Qituˊwg̣i" |
| čiñ | ckt | proposed | Čin |  |  | "from the root čiñ, identical with liñ" in a Chukchee blood-revenge term |
| Vaˊlɪrg̣ɪn | ckt | proposed |  |  | a man's name: the eldest of the brother-avengers in Aiñanwaˊt's story of blood-revenge | "His name / was Vaˊlɪrg̣ɪn" |
| Eˊrmeč | ckt | proposed |  |  | a word of the title of a folk-tale of a violent man among the Maritime people, rendered as a whole “Violent-One Murdered” | tale title "Violent-One Murdered” (Eˊrmeč ɪn tɪˊmyo)" |
| ɪn | ckt | proposed |  |  | a word of the title of a folk-tale of a violent man among the Maritime people, rendered as a whole “Violent-One Murdered” | part of tale title "Violent-One Murdered” (Eˊrmeč ɪn tɪˊmyo)" |
| tɪˊmyo | ckt | proposed |  |  | a word of the title of a folk-tale of a violent man among the Maritime people, rendered as a whole “Violent-One Murdered” | part of tale title "Violent-One Murdered” (Eˊrmeč ɪn tɪˊmyo)" |
| liˊñɪlɪt | ckt | proposed |  | avengers |  | "he called them “avengers” / (liˊñɪlɪt)"; unmarked native form in the Chukchee law chapter |
| ᴇʟaˊnaw-mêˊrg̣a | ckt | proposed |  | (from) mother, woman- … grandparent | from an angler’s incantation taunting the fish, freely “from your mother’s mother” | "the angler uses an incantation" of the Chukchee; "the ancient enemies of the Chukchee tribe" |
| qamêˊ-loᵋ-tɪˊnpɪk | ckt | proposed |  | in eating face-kicking | from an angler’s incantation: a kick in the face received during a meal | "the angler uses an incantation" of the Chukchee |
| g̣ag̣tɪnɪmčaˊw-ê-hɪt | ckt | proposed |  | having received a lesson-art … thou | from an angler’s incantation, freely “you have received a lesson of prudence” | "the angler uses an incantation" of the Chukchee |
| tan˙ñɪnaˊqut | ckt | proposed |  | big taˊn˙ñɪt | in an angler’s incantation, meaning the fishes, likened to the ancient enemies of the Chukchee | "the ancient enemies of the Chukchee tribe" in the angler's incantation |
| eˊmi | ckt | proposed |  | where (are they)? | from an angler’s incantation | "Oh, oh! taˊn˙ñɪt big where (are they)?" Chukchee incantation |
| G̣ɪk | ckt | proposed | g̣ɪk |  |  | "G̣ɪk, g̣ɪk, g̣ɪk, kɪrña-takaˊlhɪn qäiñeˊwkun" Chukchee angler's incantation |
| g̣ɪk | ckt | proposed |  | Oh | a cry in the angler’s incantation spoken when a fish is caught | "G̣ɪk, g̣ɪk, g̣ɪk, kɪrña-takaˊlhɪn qäiñeˊwkun" Chukchee angler's incantation |
| kɪrña-takaˊlhɪn | ckt | proposed |  | old male mate | in the angler’s incantation spoken over a caught fish, freely “your elder companion” | "G̣ɪk, g̣ɪk, g̣ɪk, kɪrña-takaˊlhɪn qäiñeˊwkun" Chukchee angler's incantation |
| qäiñeˊwkun | ckt | proposed |  | call him | from the angler’s incantation spoken over a caught fish | "G̣ɪk, g̣ɪk, g̣ɪk, kɪrña-takaˊlhɪn qäiñeˊwkun" Chukchee angler's incantation |
| qäl-vil | ckt | proposed |  | misfortune-value |  | "Chukchee language has several expressions for weregild. One of these is / qäl-vil" |
| Puˊurɪn | ckt | proposed |  | exchange |  | "Chukchee language has several expressions for weregild" |
| Puurɪˊtkulɪn | ckt | proposed |  | the exchanger |  | "Chukchee language has several expressions for weregild" |
| Kɪˊtkau | ckt | proposed |  | hard return |  | "Chukchee language has several expressions for weregild" |
| Ñɪˊrkɪčvai | ckt | proposed |  | shame-pay |  | "Chukchee language has several expressions for weregild" |
| qun-g̣ekeˊñä | ckt | proposed |  | single driving-team |  | "with a single driving-team (qun-g̣ekeˊñä)" at the Anui fair among Chukchee |
| liˊnliñqin | ckt | proposed |  | dear to his heart |  | "dear to his / heart” (liˊnliñqin)" in Chukchee law chapter |
| Vaatuˊwg̣ê | ckt | proposed |  |  | a man's name: one of three brother-avengers, who lamed Peñeˊwg̣i in a drunken wrestling-match | "another young Chukchee, whose name was Peñeˊwg̣i" and "Vaatuˊwg̣ê by name" |
| Peñeˊwg̣i | ckt | proposed |  |  | a man's name: a young Chukchee lamed for life by Vaatuˊwg̣ê in a drunken brawl | "another young Chukchee, whose name was Peñeˊwg̣i" |
| Peñelquˊt | ckt | proposed |  |  | a man's name: the cousin of Peñeˊwg̣i | "his cousin / Peñelquˊt" of the Chukchee Peñeˊwg̣i |
| Uˊmkuum | ckt | proposed |  |  | a man's name: a Chukchee of the Upper Anui who violated another man's wife | "the wife of another Chukchee, Oˊoqai" in the Upper Anui country |
| Oˊoqai | ckt | proposed |  |  | a man's name: a Chukchee of the Upper Anui country whose wife was violated | "the wife of another Chukchee, Oˊoqai" |
| Rɪˊnto | ckt | proposed |  |  | a man's name: a man of Maritime extraction who challenged the author to wrestle at the Anui fair | "of Maritime extraction, Rɪˊnto by name" (Maritime Chukchee) |
| Leuˊtɪqai | ckt | proposed |  |  | a man's name: an acquaintance of the author's whose reindeer were stolen by herdsmen | "One of my acquaintances, Leuˊtɪqai by name" among the Chukchee |
| Palauˊ | ckt | proposed |  |  | a river where, by one owner’s account, herdsmen stole many reindeer in summer | "on the Palauˊ River" in the Chukchee reindeer country |
| Qoptɪˊɪrg̣ɪn | ckt | proposed |  |  | a man's name: a young man caught eating a stolen reindeer | "Qoptɪˊɪrg̣ɪn, son of Tɪˊqo" of Chukchee herdsmen |
| Tɪˊqo | ckt | proposed |  |  | a man's name: the father of Qoptɪˊɪrg̣ɪn | "Qoptɪˊɪrg̣ɪn, son of Tɪˊqo" of Chukchee herdsmen |
| Leuˊtɪqäi | ckt | proposed | Leuˊtɪqai |  |  | "Leuˊtɪqäi was a man of about fifty and of mild temper"; same acquaintance as Leuˊtɪqai |
| Quluˊči | ckt | proposed |  |  | a place whose dog-drivers were robbed by the people of Luᵋˊren on their way home from the Pacific shore | "the people of Quluˊči, who complained of the inhabitants of / Luᵋˊren" Chukchee places |
| Qoplaˊnto | ckt | proposed |  |  | a man's name: a Chukchee of Mariinsky Post who robbed two travellers of their brandy | "a Chukchee of Mariinsky Post, Qoplaˊnto by name" |
| aig̣ɪs˙qaoroˊn | ckt | proposed |  | master’s side … the left one | the part of the sleeping-room that a father cedes to his married son | "the master’s side (aig̣ɪs˙qaoroˊn, “the left one.”)" Chukchee house custom |
| Akɪmlɵˊkê | ckt | proposed |  |  | a man's name: a herdsman on the Wolverene River whose inherited herd was claimed by two other kinsmen | "Akɪmlɵˊkê was a “strong man” (eˊrmečɪn)" among the Chukchee |
| Uˊmkɪ | ckt | proposed |  | polar bear |  | "whose name was Uˊmkɪ (“polar bear”)" |
| G̣iˊg̣g̣rin | ckt | proposed |  | Geek Cape |  | "called in Chukchee G̣iˊg̣g̣rin" |
| Niˊtkal | ckt | proposed |  |  | a man's name: a Chukchee taken captive at the Lower Kolyma, in a Russian report of 1710 | "Niˊtkal, according to his Chukchee name" |
| yɪkɪrg̣aˊulɪt | ckt | proposed |  | (large-) mouthed | the name of the Diomede Islanders, for their labrets; a Russian report’s “(large) toothed people” | "the Chukchee “(large-) mouthed” (yɪkɪrg̣aˊulɪt)" |
| Liliˊña | ckt | proposed |  |  | a woman's name: a Chukchee captive listed at Nishne-Kolymsk in 1762 | "a Chukchee native, Liliˊña" |
| Ciˊčeñe | ckt | proposed |  |  | a woman's name: probably the name written Shishukha for a Chukchee-born Cossack widow in documents of 1811 | "born a Chukchee woman, / Shishukha (probably Ciˊčeñe)" |
| Kiˊxmi | ypk | proposed | Kīˊxmi |  |  | "Asiatic Eskimo Kiˊxmi (p. 21)" |
| Keˊka | und | proposed |  |  | a man's name: a man of Chuvantzy stock on the Big River, made interpreter at the Anui fair in a Chukchee story | the editor's ruling: a man of Chuvantzy stock, his name's language unsettled — "Keˊka, a man of Chuvantzy stock"; name follows the people the book places its bearer with |
| Eeñeiˊvu | ckt | proposed |  |  | a man's name: a Chukchee strong man to whom a paper about stopping the war was taken, in a tale | "Eeñeiˊvu, and carried a paper relating to the stopping of the war" in the Chukchee peace narrative; book does not mark it other (page 168 lacks gt, so bearer's people not seen) |
| Gêlaˊɪrg̣ɪn | ckt | proposed |  | Marmot |  | "Gêlaˊɪrg̣ɪn (“Marmot”)" called the "Chaun Chukchee Chief." |
| maˊrxid-uˊo | yux | proposed |  | child born by a maiden |  | "adopted from the Yukaghir maˊrxid-uˊo (i.e., “child born by a maiden”)" |
| Kɪlaˊtɪ | ckt | proposed |  |  | a man's name: a Chukchee of the village of Valkaˊʟ̣ên who told the author about Father Venedict's journey | "Kɪlaˊtɪ, a Chukchee in the village of Valkaˊʟ̣ên" |
| Iruˊ-veˊem | ckt | proposed |  |  | a river on the way south to the village Rêˊtkên, where the wind is said to blow all the time | "near the river Iruˊ-veˊem, the wind blows all the time" on the Chukchee shore |
| Čeˊlqar | und | ratified |  |  | a man's name: a young native friend of the author's at Indian Point who had taught himself the letters of the alphabet | "Čeˊlqar by name" among "my younger native friends"; und, the editor's ruling 2026-12-25: of Indian Point, where Chukchee and Eskimo intermarried much |
| mɪčuˊkwun | ckt | proposed |  | louse-catcher | the Reindeer Chukchee name for an old shirt bought from the Russians | "The Reindeer Chukchee occasion- / ally put on an old shirt" ... "They call it “louse- / catcher” (mɪčuˊkwun)" |
| l’Académie | none | proposed |  |  |  | "Bulletin de l’Académie Impériale des Sciences"; part of a French title, French having no code |
| Impériale | none | proposed |  |  |  | "l’Académie Impériale des Sciences"; part of a French title, French having no code |
| sér | none | proposed |  |  |  | "des Sciences. 5° / sér.) X, 3"; abbreviated French "série" in a bibliographic reference, French having no code |
| Ајӈан̀ва́т | ckt | proposed |  |  | a man's name: a Chukchee who from January 1896 helped the author learn the language and spoke very poor Russian | "съ чистой чукотской / рѣчью. Этому много способствовало то, что Ајӈан̀ва́т" |
| ора́wеðат | ckt | proposed |  | людьми | "people" (printed in the instrumental); the Chukchee call only themselves so | "чукчи вообще людьми (ора́wеðат) называютъ только самихъ / себя" |
| эӈэ́ӈэlыӈӓ | ckt | proposed |  |  | part of the term эӈэ́ӈэlыӈӓ lо́о, one of two names for accounts of shamans' visions | "такъ называемыхъ эӈэ́ӈэlыӈӓ lо́о"; a term among the Chukchi texts |
| lо́о | ckt | proposed |  |  | the word in the titles of accounts of shamans' visions, as in эӈэ́ӈэlыӈӓ lо́о | "такъ называемыхъ эӈэ́ӈэlыӈӓ lо́о или ан̀а́ӈыlы-ва́ырђын"; term in a Chukchi collection |
| ан̀а́ӈыlы-ва́ырђын | ckt | proposed |  | шаманскихъ видѣній | "shamanistic visions" (printed in the genitive); the other name beside эӈэ́ӈэlыӈӓ lо́о | "эӈэ́ӈэlыӈӓ lо́о или ан̀а́ӈыlы-ва́ырђын"; term in a Chukchi collection |
| нымту́мђын | ckt | proposed |  | сосѣдъ на стойбищѣ | "neighbour at the camp"; a name given only to poor, dependent neighbours who live by the camp master's generosity and do him services | "чукчи / говорятъ, что самый послѣдній нымту́мђын имѣетъ также свои собственныя" |
| Кутјэ́ўт | ckt | proposed |  |  | a woman's name: a Chukchee storyteller from whom the author wrote down many texts | "Записано на р. Острокаменной отъ чукчанки Кутјэ́ўт" |
| Тот-төмwа́ткен | ckt | proposed |  |  | "of the beginning of creation": the opening word of Тот-төмwа́ткен пы́ӈыlте, the title of the creation tales | "принятому также чукотскими сказочниками. / Группа I: Тот-төмwа́ткен пы́ӈыlте" |
| пы́ӈыlте | ckt | proposed |  |  | 'tidings, accounts'; used alone, the Chukchee common name for the creation tales and the war traditions | "по опредѣленію чукочъ а̂ӄӓlыlэ́ткін пы́ӈыlте" |
| тот-төмwатта́ђныкен | ckt | proposed |  |  | another form of тот-төмwа́ткен, in the name of the creation tales | "принятому также чукотскими сказочниками. / Группа I: Тот-төмwа́ткен пы́ӈыlте или тот-төмwатта́ђныкен пы́ӈыlте" |
| а̂тто́оl | ckt | proposed |  |  | in па́нена а̂тто́оl, "still earlier (than that)", which storytellers often add to the name of the creation tales | "Сказочники часто прибавляютъ еще па́- / нена а̂тто́оl"; Chukchi storytellers |
| lы́l-lѵ́мӈыlте | ckt | proposed |  | настоящія сказки |  | "по опредѣленію чукотскихъ сказочниковъ lы́l-lѵ́мӈыlте" |
| Кэ́lє | ckt | proposed |  | злыхъ духахъ | "evil spirits" (printed in the locative); in the tales also man-eating giants, and invisible spirits that bring disease and death | "Чукчи иногда называютъ мѣсяцъ также солнцемъ / Кэ́lє" |
| lѵ́мӈыl | ckt | proposed |  |  | 'tale': the word in tale titles, as in та́н̀ӈен lѵ́мӈыl, a Russian tale | "въ такъ называемыя сказочныя времена» lѵ́мӈыl тађне́пу" |
| тађне́пу | ckt | proposed |  |  | in lѵ́мӈыl тађне́пу, "in the so-called tale times" | "въ такъ называемыя сказочныя времена» lѵ́мӈыl тађне́пу" |
| та́н̀ӈен | ckt | proposed |  |  | the adjective from 'Tanngin', said of what is Russian, as in та́н̀ӈен wе́т̀һаw and та́н̀ӈен lѵ́мӈыl | "въ противоположность та́н̀ӈен wе́т̀һаw" |
| а̂ӄӓlыlэ́ткін | ckt | proposed |  |  | 'of the times of strife': in а̂ӄӓlыlэ́ткін пы́ӈыl, the traditions of the wars with neighbouring tribes | "по опредѣленію чукочъ а̂ӄӓlыlэ́ткін пы́ӈыlте" |
| та́н̀ӈыт | ckt | proposed |  | таньгами | "the Tannit" (printed in the instrumental); a collective name for the Koryak, the Chuvantzy and the Russians | "чукочъ съ различными сосѣдними племенами, главнымъ образомъ таньгами / и айванами (та́н̀ӈыт и а́јванат)" |
| а́јванат | ckt | proposed |  | айванами | "the Aiwan" (printed in the instrumental); a collective name for the peoples of Eskimo origin in Asia, America and the islands between | "таньгами / и айванами (та́н̀ӈыт и а́јванат)" |
| Эlэ́нді | ckt | proposed |  |  | a man's name: the hero of a war tale about him and his sons | "объ Эlэ́нді и его сыновьяхъ" |
| Та́lо | ckt | proposed |  |  | a man's name: the hero of tale No. 135, a Chukchee child brought up by the Tannit | "Та́lо, воспитаннику таньговъ" |
| іӈыпчі́кыт | ckt | proposed |  | морскіе оборотни |  | "у чукочъ являются чудовища морскаго, вѣрнѣе при- / морскаго характера, іӈыпчі́кыт" |
| Коча́ткө | ckt | proposed |  | Чудовище въ видѣ бѣлаго медвѣдя съ костянымъ тѣломъ и шестью лапами | "a monster in the form of a white bear with a bony body and six paws" | "у чукочъ являются чудовища морскаго" |
| еlђ | ckt | proposed |  |  |  | "чукчи называютъ сами себя дѣтьми бѣломорской женщины еlђ" |
| а́ӈӄа-ӈаw-јыто́от | ckt | proposed |  |  |  | "чукчи называютъ сами себя дѣтьми бѣломорской женщины еlђ / -а́ӈӄа-ӈаw-јыто́от" |
| Эlэ́нд̀і | ckt | proposed |  |  | a man's name: the hero of a war tale about him and his sons | "въ разсказѣ объ / Эlэ́нд̀і старикъ посылаетъ своихъ дѣтей на море" |
| аӈӄа́төl | ckt | proposed |  | морской кусокъ |  | "аӈӄа́төl «морской кусокъ» составляетъ предметъ осо- / беннаго пристрастія даже чукотскихъ оленеводовъ" |
| Тенантө́мӈы | ckt | proposed |  | творецъ | "creator"; the maker of the world in the creation tales | "Твор- / цомъ міра вездѣ является Тенантө́мӈы" |
| Ӈа́рђынен | ckt | proposed |  | вселенная |  | "высшая божественная сила опредѣ- / ляется именемъ Ӈа́рђынен" |
| Ја́јвач-ва́ырђын | ckt | proposed |  | милосердное бытіе | "merciful being"; one of the names of the highest divine power | "общихъ представленій о Ӈа́рђынен и Ја́јвач-ва́ырђын вся / внѣшняя природа представляется чукчамъ живою" |
| Кано́урђын | ckt | proposed |  | зенитъ |  | "Чукчи вообще отличаютъ больше двадцати направленій румба"; "Кано́урђын / «зенитъ»" |
| Тӈа́ырђын | ckt | proposed |  | разсвѣтъ |  | "Тӈа́ырђын «разсвѣтъ», которые тоже пріурочиваются къ верховному" |
| Аӈа̀ӈ-ва́ырђын | ckt | proposed |  | божественное бытіе |  | "упоминается, въ качествѣ его товарища, Аӈа̀ӈ-ва́ырђын"; Bogoras thinks the idea, not the word, borrowed from the Russians |
| энэӈ/аӈаӈ | ckt | proposed |  | духъ | "spirit"; now used chiefly of the Russian Christian God | "слово энэӈ/аӈаӈ, которое собственно означаетъ / «духъ»" |
| ӄа́а-ва́ырђын | ckt | proposed |  | оленью вѣру | "reindeer faith" (printed in the accusative); what Chukchee living near Russian settlements come to consider their rites | "частную / «оленью вѣру» (ӄа́а-ва́ырђын)" |
| Та́н̀ӈен | ckt | proposed |  | Таньгинъ | "the Tanngin"; in this creation tale the second maker of men, who contends with the Creator | "Та́н̀ӈен wе́т̀һаw — собственно «таньгинское слово». Въ чукотскомъ языкѣ" |
| wе́т̀һаw | ckt | proposed |  |  | 'word, speech', in phrases such as та́н̀ӈен wе́т̀һаw, a Tanngin word | "Въ чукотскомъ языкѣ / есть около десятка словъ, которыя чукчи называютъ русскими, таньгинскими" |
| кама́к | ckt kpy | ratified |  | болѣзнь |  | "Эти слова употребляются исключительно въ чукотско-русскомъ жаргонѣ"; Bogoras is inclined to think them Chuvan in origin; aligned with The Chukchee (the editor's ruling in The Chukchee: "Kaˊmak means in Koryak “evil spirit,”"); ckt kpy, the editor's ruling 2026-12-23: Koryak, and "The word kaˊmak is used also in Chukchee for the “spirit of disease”" (The Chukchee, 2-038) |
| кама́ката | ckt kpy | ratified |  | умирать |  | "Эти слова употребляются исключительно въ чукотско-русскомъ жаргонѣ"; кама́ката; Chuvan origin only suspected; aligned with The Chukchee (the plural of кама́к; the editor's ruling in The Chukchee: "Kaˊmak means in Koryak “evil spirit,”"); ckt kpy, the editor's ruling 2026-12-23: Koryak, and "The word kaˊmak is used also in Chukchee for the “spirit of disease”" (The Chukchee, 2-038) |
| кајтака́lђын | kpy | proposed |  | братъ |  | "кајтака́lђын — «братъ», рыђна́lђын — «волкъ»"; In the Chukchi-Russian jargon; Chuvan origin only suspected; aligned with The Chukchee (as The Chukchee rules Kaitakaˊlhɪn, Koryak) |
| рыђна́lђын | kpy | proposed |  | волкъ |  | "рыђна́lђын — «волкъ», эӈэ́ӈ"; In the Chukchi-Russian jargon; Chuvan origin only suspected; aligned with The Chukchee (as The Chukchee rules Rɪhnaˊlhɪn, Koryak) |
| эӈэ́ӈ | ckt | proposed |  | «Богъ» … «шаманскій духъ, богъ» | "God"; "shamanistic spirit, god" | "отъ эӈэ́ӈ — «шаманскій духъ, богъ»"; also in the Chukchi-Russian jargon list on 1-028 |
| а́таl-та́н̀ӈыт | ckt | proposed |  | чуванцы | "the Chuvantzy" | "чуванцы а́таl-та́н̀ӈыт (э́тэl/а́таl / есть національное имя чуванцевъ)" |
| ча́ј | ckt | proposed |  | чай |  | "ча́ј — «чай»"; "получили / въ языкѣ полное право гражданства"; Russian loan in Chukchi |
| та́аӄ | ckt | proposed |  | табакъ |  | "та́аӄ — «табакъ»"; "получили / въ языкѣ полное право гражданства"; Russian loan in Chukchi |
| ча́ӄар | ckt | proposed |  | сахаръ | "sugar" | "ча́ӄар — / «сахаръ»"; "получили / въ языкѣ полное право гражданства". Russian loan in Chukchi |
| му́lэмуl | ckt | proposed |  | мыло |  | "му́lэмуl — «мыло»"; "получили / въ языкѣ полное право гражданства"; Russian loan in Chukchi |
| ко́некон̀ | ckt | proposed |  | конь |  | "ко́некон̀ — «конь»"; "получили / въ языкѣ полное право гражданства"; Russian loan in Chukchi |
| коро́wаlђын | ckt | proposed |  | корова |  | "коро́wаlђын — «корова» получили / въ языкѣ полное право гражданства"; Russian loan in Chukchi |
| ӄо́рен | ckt | proposed |  |  | 'reindeer', in ӄо́рен е́тын, the reindeer master, and ӄо́рен кынта́ырђын, luck in reindeer | "«оленій хозяинъ» (ӄо́рен е́тын), и въ представленіи такихъ чукочъ" |
| е́тын | ckt | proposed |  |  | 'master, owner', in phrases for the master spirit of a domain, as ӄо́рен е́тын | "(ӄо́рен е́тын), и въ представленіи такихъ чукочъ" |
| Ку́ркыl | ckt | proposed |  | каркающій |  | "Воронъ на- / зывается Ку́ркыl «каркающій»"; In a Chukchi tale note |
| та́јӈыкут | ckt | proposed |  | отстранители несчастій | "averters of misfortunes"; bundles of small, roughly made wooden figures, the chief part of the household sacred objects | "та́јӈыкут буквально «отстранители несчастій»" |
| Ры́нтеў | ckt | proposed |  |  | a man's name: the son of the great shaman Мээ́мђын in the tale of the Scabby Shaman, an example of the mocking, evil shaman | "въ сказкѣ о Чесоточномъ Шаманѣ №78 / воронъ избавляетъ Ры́нтеў отъ смертельной опасности" |
| Lу́рэн | ckt | proposed |  |  | a land of the creation tale, where the forefathers of the maritime people were made from seal bones | "двѣ раздѣльныя страны Lу́рэн и Кэ́- / ӈычвэў" |
| пе́ркат | ckt | proposed |  | столпообразные каменные кеку́рья | "pillar-like stone stacks" (plural), which the Chukchee take to be petrified people | "столпообразные каменные кеку́рья (пе́ркат)"; "Чукчи считаютъ ихъ окаменѣвшими людьми" |
| кеку́рья | ru | proposed |  |  | the plural of кекуръ, the Kolyma Russians' word for a tall pillar-like stone on mountain spurs and sea cliffs | "столпообразные каменные кеку́рья (пе́ркат), очень часто встрѣчающіеся"; a Russian word in the Russian prose, glossed by the native пе́ркат |
| Мээ́мђына | ckt | proposed |  |  | a man's name, here in the genitive: a great shaman, a reindeer man, in the tale of the Scabby Shaman | "послы Мээ́мђына въ странѣ Чесоточнаго шамана" |
| Кэ́lэт | ckt | proposed |  | злые духи |  | "Племя это называется Кэ́lэт"; Chukchi conception |
| Муłу́wђі | ckt | proposed |  |  | a man's name: a shaman in tale No. 84, whose son is also a shaman | "Въ сказкѣ о сынѣ Муłу́wђі (№ 84)" |
| ме́lђы-та́н̀ӈыт | ckt | proposed |  | огнивные таньги | "fire-steel Tannit"; the Chukchee name for the Russians | "получили у чукочъ названіе огнивныхъ таньговъ — / ме́lђы-та́н̀ӈыт" |
| ђы́рђыр | ckt | proposed |  | видоизмѣненія деревяннаго огнива | "variants of the wooden fire-drill", which are idols and deities among the Chukchee | "ђы́рђыр или өкка́мак, составляющіе / видоизмѣненія деревяннаго огнива, являются у чукочъ идолами" |
| өкка́мак | ckt kpy | ratified |  | амулетъ изъ дерева въ видѣ грубаго изображенія человѣка | "a wooden amulet in the form of a rough image of a man" | "өкка́мак, составляющіе / видоизмѣненія деревяннаго огнива, являются у чукочъ идолами"; aligned with The Chukchee (as The Chukchee rules ok-kaˊmak, Koryak); ckt kpy, the editor's ruling 2026-12-23: Koryak, and "The word kaˊmak is used also in Chukchee for the “spirit of disease”" (The Chukchee, 2-038) |
| ӄа́а-ра́мкын | ckt | proposed |  | оленный человѣкъ |  | "Ламутъ-тунгусъ по / чукотски ӄа́а-ра́мкын" |
| ӄор-емте́ | ckt | proposed |  |  |  | "по / чукотски ӄа́а-ра́мкын «оленный человѣкъ», и въ частности ламутъ ӄор-емте́" |
| ђырђо̀р-ра́мкын | ckt | proposed |  | верхній народъ |  | "Жители вселенной, находящейся надъ нами, называются ђырђо̀р-ра́мкын" |
| тӈа́ырђы-ра́мкын | ckt | proposed |  | народъ разсвѣта |  | "тӈа́ырђы-ра́мкын «народъ разсвѣта». По представленію чукочъ" |
| је̂̀-пкіт-тэ́ђын | ckt | proposed |  | земленебеснаго рубежа | "the earth-sky boundary"; people reach it on foot and climb from it to the upper people | "достигнувъ земленебеснаго / рубежа (је̂̀-пкіт-тэ́ђын)"; a term of the Chukchi cosmology |
| Куніӈӓ | ckt | proposed | Ку́ніӈӓ |  |  | "въ сказкѣ о Куніӈӓ (№ 79) герой"; a name in a Chukchi tale |
| А̂ттыђы́ткы | ckt | proposed | Аттыђы́ткы |  |  | "въ / сказкѣ объ А̂ттыђы́ткы (№ 86)"; a name in a Chukchi tale |
| еўча̀ӈ | ckt | proposed |  |  |  | "называютъ сами себя еўча̀ӈ / -ра́мкын «нижній народъ»" |
| ра́мкын | ckt | proposed |  | нижній народъ |  | "называютъ сами себя еўча̀ӈ / -ра́мкын «нижній народъ»" |
| уwі́ріт | ckt | proposed |  | душу | "soul"; the soul of the boy, held bound by the Bird Woman | "верхняго народа живуть также души (уwі́ріт) съ нашей земли" |
| ђырђо̀р | ckt | proposed |  |  |  | "попадаютъ въ страну ђырђо̀р / -ра́мкын"; of the Chukchi cosmology |
| Кітыlку́т | ckt | proposed |  |  | a man's name: a shaman rich in reindeer in tale 66, who moves his camp up into the sky | "Такова сказка о Кітыlку́т’ѣ № 66" |
| у́нп-э́ӈэр | ckt | proposed |  | Воткнутый Колъ звѣзда |  | "Полярная Звѣзда — у́нп-э́ӈэр «Воткнутый Колъ звѣзда»" |
| Wу́с̧ӄуус̧ | ckt | proposed |  | вечеру и тьмѣ … Тьма | "evening and darkness", "Darkness"; darker reindeer are chosen for its sacrifices, and it is one of the suitors in tale 86 | "при / жертвахъ вечеру и тьмѣ (Wу́с̧ӄуус̧) выбираются олени потемнѣе" |
| Аттыђы́ткы | ckt | proposed |  |  | a man's name: the young shaman of tale 86, who beats the Sun, the Moon and the other suitors and wins the daughter of Earth | "но шаманъ Аттыђы́ткы побѣждаетъ его" |
| кэ́lє-ті́ркіір | ckt | proposed |  | солнцемъ Кэ́lє | "the kele sun"; a name sometimes given to the moon | "Чукчи иногда называютъ мѣсяцъ также солнцемъ / Кэ́lє (кэ́lє-ті́ркіір)" |
| ја́нөт-lа́ўт | ckt | proposed | Ја́нөт-lа́ўт |  |  | "звѣзды Передняя Голова и Задняя Голова (ја́нөт-lа́ўт и ја́аl-lа́ўт)"; stars of the Chukchi tales |
| ја́аl-lа́ўт | ckt | proposed | Ја́аl-lа́ўт |  |  | "Передняя Голова и Задняя Голова (ја́нөт-lа́ўт и ја́аl-lа́ўт)"; stars of the Chukchi tales |
| аӈа̀р-очо́тте | ckt | proposed |  | начальниками другихъ звѣздъ … вождями звѣздъ | "chiefs of the other stars", "leaders of the stars"; said of Arcturus and Vega | "называются / вождями звѣздъ — аӈа̀р-очо́тте"; in the Chukchi cosmology |
| Руlтэ́ннін | ckt | proposed |  | Оріонъ | "Orion"; an archer in the star tales, held to give good tunes | "Оріонъ есть стрѣлокъ Руlтэ́ннін" |
| ӈаўс̧ӄађо́мкын | ckt | proposed | Ӈаус̧ӄађо́мкын |  |  | "женщинъ, ожидающихъ жениха» (ӈаўс̧ӄађо́мкын т. е. Плеяды)" |
| че́lђө-ма́ӄом | ckt | proposed |  | Стрѣла съ мѣднымъ оконечникомъ … Альдебаран | "arrow with a copper tip", "Aldebaran"; the arrow Orion shot at the Pleiades | "съ мѣднымъ оконечникомъ (че́lђө-ма́ӄом т. е. Альдебаран)" |
| чіђэ̀ј-вэ́эм | ckt | proposed | Чіђэ̀ј-вэ́эм |  |  | "тянется Песчаная рѣка (чіђэ̀ј-вэ́эм)"; Chukchi star lore |
| ыlвэ́мкын | ckt | proposed |  | группа оленей … Кассіопея | "a group of reindeer", "Cassiopeia"; it grazes on an island of the Sandy River in the sky | "пасется группа оленей (ыlвэ́мкын т. е. Кассіопея" |
| ра́lе | ckt | proposed |  |  |  | "«звѣзды, катающіяся съ горы» (ра́lе / -ана́тте т. е. падающія звѣзды)"; Chukchi star lore |
| ана́тте | ckt | proposed |  |  |  | "(ра́lе / -ана́тте т. е. падающія звѣзды)"; Chukchi star lore |
| руlт-эӈэ́тті | ckt | proposed |  | «звѣзды, ходящія въ сторону» … планеты | "stars that go off to the side", "planets" | "«звѣзды, ходящія въ сторону» (руlт-эӈэ́тті / т. е. планеты)" |
| ӈыł-аӈа́тте | ckt | proposed |  | «звѣзды дымящіяся» … кометы | "smoking stars", "comets" | "«звѣзды дымящіяся» (ӈыł-аӈа́тте т. е. кометы)" |
| Ђыто́łап | ckt | proposed |  | Венера … прозрачныя ребра | "Venus", "transparent ribs" | "Венера называется Ђыто́łап (прозрачныя ребра)" |
| міlутэ́мкын | ckt | proposed |  | группа зайцевъ |  | "передающій имена многихъ чукотскихъ со- / звѣздій"; "очевидно міlутэ́мкын — «группа зайцевъ»" |
| раў | ckt | proposed | рэ́ў |  |  | "Поясъ Оріона онъ называетъ раў", Nordquist's spelling of the Chukchi "рэ́ў — «китъ»" |
| рэ́ў | ckt | proposed |  | китъ |  | "рэ́ў — «китъ»", correcting Nordquist's record of "многихъ чукотскихъ со- / звѣздій" |
| Ӈі́тһіlын | ckt | proposed | Ђы́тһыlын |  |  | "считаются смѣнными товарищами въ бракѣ", in the account of Chukchi marriage |
| э́ррі | ckt | proposed | є́ррі |  |  | "смѣнными товарищами въ бракѣ: Ӈі́тһіlын э́ррі" |
| ђэӈэ́wту́мђӓ | ckt | proposed | ђэӈэwту́мђӓ |  |  | "Тӈа́ырђын ђэӈэ́wту́мђӓ", the "смѣнными товарищами въ бракѣ" of the Chukchi account |
| А̂́ттымlу̂ | ckt | proposed |  | Костяное лицо | "Bone Face"; a man's name: a strong man of tradition, hero of tale 136, who always goes in armor | "настоящій силачъ, прозвище дали ему таньги", hero of a tale "Записано отъ чукчи Айвана"; the form is left unmarked |
| Эlэ́ннут | ckt | proposed |  |  | a Chukchee strong man of the war tales | "Эlэ́ннут — это самая любимая фигура этихъ разсказовъ", a hero of Chukchi war traditions |
| у́тты-рэ́мкын | ckt | proposed |  | люди лѣса |  | "«люди лѣса» (у́тты-рэ́мкын) боятся" |
| Кора́wђе | ckt | proposed |  |  | a man's name: a Chukchee shaman who told the author how all nature is alive; the vision in No. 144 is his | "Шаманъ Кора́wђе такъ опредѣлялъ мнѣ" |
| еты́нвыт | ckt | proposed |  | хозяевами | "masters"; invisible beings who rule particular regions and kinds of things | "Чукотскіе / еты́нвыт изображаются нѣсколько иначе" |
| уwі́рітті | ckt | proposed |  | душами людей | "the souls of people", on which the kele are said to feed | "что они питаются душами / людей (уwі́рітті)", of the Chukchi Кэ́lє |
| понта́ырынкен | ckt | proposed |  | любитель печени |  | "Чукчи называютъ его понта́ырынкен «любитель печени»" |
| ме́мыlӄај | ckt | proposed |  | тюленчиками … Тюленчикъ | "little seals", "Little Seal"; kele who net people like seals, and in the tales a seal who comes as a suitor | "Тюленчикъ (ме́мыlӄај) и песъ", suitors "на человѣческихъ стойбищахъ" in the Chukchi tales |
| у́јwеl | ckt | proposed | у́јwэl |  |  | "или шаманскому воздѣйствію / (у́јwеl) или дѣйствію Кэ́lє", Chukchi belief |
| іӈыпчі́ӄыт | ckt | proposed | іӈыпчі́кыт |  |  | "Таковы дельфины (іӈыпчі́ӄыт), морскіе оборотни", among the beings of the Chukchi tales |
| Мырђ-у́мӄы | ckt | proposed |  |  | a fabulous white bear of the tales, which lures unwary travelers in a snowstorm with plaintive calls | "бѣлый медвѣдь Мырђ-у́мӄы, заманивающій въ бурю" |
| Рэ́ккэ | ckt | proposed |  |  | a fabulous monster of the tales with a huge head and leaf-shaped ears that catch the rustle of a gadfly's wings | "Рэ́ккэ съ огромной головой", a fabulous being of the Chukchi tales |
| А́јђынто | ckt | proposed |  | Чутье духа вышло | "the spirit's scent has come out"; a name usually given to a shaman's wild-reindeer spirit, and the name in the title of tale 98 | "которому даютъ обыкновенно имя А́јђынто" |
| Енмы-та́аӈ | ckt | proposed |  | Горное Эхо женщину | "the Mountain Echo woman"; counted among the kele in tale 96, though drawn as an ordinary woman | "и Горное Эхо женщину (Енмы-та́аӈ № 96)", a Кэ́lє of the Chukchi tales |
| ја́нр̌а-ка́lат | ckt | proposed |  | особые Кэ́lє |  | "называются также ја́нр̌а-ка́lат «особые Кэ́lє»" |
| эӈэ́ӈыlыт | ckt | proposed |  | духо-вдохновенные | "the spirit-inspired"; people with a special shamanic power | "такъ называемые «духо- / вдохновенные» (эӈэ́ӈыlыт, отъ эӈэ́ӈ — «шаманскій духъ, богъ»)" |
| јырка̀-lа́ўl | ckt | proposed |  | женоподобный мужчина |  | "јырка̀-lа́ўl «женоподобный мужчина»" |
| ӄа́чыкычһеча | ckt | proposed |  | подобная мужчинѣ (женщина) |  | "ӄа́чыкычһеча «подобная муж- / чинѣ (женщина)»" |
| Јырка̀-lа́ўl | ckt | proposed | јырка̀-lа́ўl |  |  | "Јырка̀-lа́ўl выходить замужъ", the transformed shaman of the Chukchi |
| ка́чыкычһеча | ckt | proposed | ӄа́чыкычһеча |  |  | "такъ какъ / онѣ очень рѣдки и во время моего пребыванія среди чукочъ" |
| ја́нр̌а-коlе́коl | ckt | proposed | јанр̌а̀-ӄоlе́ӄоl |  |  | "особыми духами / и ихъ голосами (ја́нр̌а-коlе́коl)", of the Chukchi transformed shaman |
| Ја́нр̌а-ка́lат | ckt | proposed | ја́нр̌а-ка́lат |  |  | "Ја́нр̌а-ка́lат вызываемые шаманами и шаманками", Chukchi shaman spirits |
| кэ́lэт | ckt | proposed | Кэ́lэт |  |  | "и просто кэ́lэт, вызываемые помимо чревовѣщанія" |
| ыlвыlу̀-кэ́lє | ckt | proposed |  | дикій олень | "wild reindeer"; one of the animal spirits of the shamans, usually named А́јђынто | "дикій олень (ыlвыlу̀-кэ́lє), которому даютъ обыкновенно имя" |
| рэ́ўlын | ckt | proposed | Рэ́ўlын |  |  | "птица-мышеловка (рэ́ўlын)", among the spirits of Chukchi shamans; "У русскихъ на Колымѣ «мышеловка»" gives the Russian name apart |
| перру́пер | ckt | proposed | Пэрру́пэр |  |  | "морская птица (перру́пер), и т. п.", among the spirits of Chukchi shamans |
| мӈі́кін | ckt | proposed | Мӈі́кін |  |  | "ӄӓӈу́р мӈі́кін «какъ во время обряда мӈік»" |
| рырампако́јӈын | ckt | proposed |  | вынималка для мяса | "implement for taking out meat"; a shaman's spirit that appears as a free-spoken old man | "вынималка для / мяса (рырампако́јӈын)", a spirit of the Chukchi shaman |
| еwчу́wђі | ckt | proposed |  | долгій |  | "подъ именемъ еwчу́wђі «долгій»" |
| ку́рђу | ckt | proposed |  |  | the first word of ку́рђу эӈэ́ӈыlын, one of two terms for evil shamans | "злыхъ шаманахъ (ку́рђу эӈэ́ӈыlын" |
| эӈэ́ӈыlын | ckt | proposed |  | духо-вдохновленныхъ людей … шаманъ | "spirit-inspired people", "shaman" | "духо-вдохновленныхъ людей (эӈэ́ӈыlын)" |
| lэwlэ́у-эӈэ́ӈыlын | ckt | proposed |  | насмѣхающійся шаманъ | "mocking shaman"; one of two terms for an evil shaman | "буквально «на- / смѣхающійся шаманъ»", the second Chukchi term for "злыхъ шаманахъ" |
| у́јwэl-ынпыӈэ́wӄӓј | ckt | proposed |  | старушка съ чарами |  | "у чукочъ владѣлицами / всякихъ волшебствъ, такова напр. у́јwэl-ынпыӈэ́wӄӓј «старушка съ чарами»" |
| Кэ́рэк | ckt | proposed |  | небольшое племя, живущее на побережьи Тихаго Океана | "a small tribe living on the coast of the Pacific Ocean"; in the tales, credited with great knowledge of sorcery | "Кэ́рэк — небольшое племя, живущее на побережьи Тихаго Океана", the name as a Chukchi tale gives it; not said to be the Kereks' own word |
| У́јwэl | ckt | proposed |  | порча, злые чары |  | "У́јwэl «порча, злые чары» представляетъ воплощеніе" |
| у́јwэl | ckt | proposed |  | порча, злые чары | "spoiling, evil charms"; its owner's malice embodied in some harmless-looking object and sent against a chosen victim | "у́јwеlті «порчи, чары» направлены исключительно ко злу", in the commentary to the Chukchi texts |
| Куку́lпын | ckt | proposed |  | Бородавчатый шаманъ |  | "Куку́lпын — Бородавчатый шаманъ" |
| Нэнэ́нэ | ckt | proposed |  | Малютка |  | "Нэнэ́нэ — Ма- / лютка, типъ молодаго шамана" |
| ва́lвы-lѵ́мӈыl | ckt | proposed |  | воронья сказка | "raven tale"; the Russian storytellers' rendering, for an animal tale named after its chief character | "Таковы ва́lвы-lѵ́мӈыl, маlо́та-lѵ́мӈыl"; "русскіе / сказочники переводятъ «воронья сказка, заячья сказка»" |
| маlо́та-lѵ́мӈыl | ckt | proposed |  | заячья сказка | "hare tale"; the Russian storytellers' rendering, for an animal tale named after its chief character | "маlо́та-lѵ́мӈыl; русскіе / сказочники переводятъ «воронья сказка, заячья сказка»" |
| Ну́тэ-ӈэ́ўт | ckt | proposed |  | Полевая женщина |  | "носитъ сказочное имя Ну́тэ-ӈэ́ўт — «Полевая женщина»" |
| Кэ́јӈын | ckt | proposed | кэ́јӈын |  |  | "называется въ сказкахъ своимъ настоящимъ именемъ / Кэ́јӈын", in the Chukchi tales |
| чэ́јвуlыӄӓј | ckt | proposed |  | ходящій пѣшкомъ |  | "чэ́јвуlыӄӓј «ходящій / пѣшкомъ»" |
| уwэ́lӓӄӓј | ckt | proposed |  | черненькій |  | "уwэ́lӓӄӓј «черненькій»" |
| мэwэ́тчы | ckt | proposed |  | живущій подъ яромъ |  | "мэwэ́тчы «живущій подъ яромъ»" |
| ты́мкыlђы | ckt | proposed |  |  |  | "которому онъ даетъ имя кошечной головы", the bear's name for man in the Chukchi tales |
| lэ́ўт | ckt | proposed |  |  |  | "имя кошечной головы (ты́мкыlђы / -lэ́ўт)", second half of the Chukchi compound |
| іw-піпы́кыlђын | ckt | proposed | Іw-піпы́кыlђын |  |  | "по чукотски іw-піпы́кыlђын" |
| Коча́тко | ckt | proposed | Коча́ткө |  |  | "тамъ-же живутъ Коча́тко и / Мырһ-у́мӄы", bears of the Chukchi tales |
| Мырһ-у́мӄы | ckt | proposed | Мырђ-у́мӄы |  |  | "живутъ Коча́тко и / Мырһ-у́мӄы, о которыхъ уже говорилось выше" |
| Ӄу́јмэ-ӈэ́ўт | ckt | proposed |  | огузье-женщина |  | "Мышь подъ именемъ Ӄу́јмэ-ӈэ́ўт — «огузье-женщина»" |
| Јі́lэ-ӈэ́ўт | ckt | proposed |  | евражка-женщина |  | "именемъ Јі́lэ-ӈэ́ўт — «евражка-женщина»" |
| ко́рђыlђын | ckt | proposed |  | маленькій паучекъ, летающій на паутинкѣ по воздуху | "a small spider that flies through the air on a thread of web"; in the tales it appears as a woman | "мелкій паучокъ (ко́рђыlђын) подъ / именемъ", in the Chukchi tales |
| Ку́рђы-ӈэ́ўт | ckt | proposed |  | сказочное названіе мелкаго паучка ко́рђыlђын | "the tale name of the small spider ко́рђыlђын"; it appears in the tales as a woman | "сказочное названіе / мелкаго паучка ко́рђыlђын" |
| Тӓ́ӄі-ӈэ́ўт | ckt | proposed |  | блестящая черная женщина |  | "въ сказкахъ имя Тӓ́ӄі-ӈэ́ўт¹) — «блестящая черная женщина»" |
| та́нӈы-ӈа́ўт | ckt | proposed |  | таньгинской женщиной |  | "Онъ называется та́нӈы-ӈа́ўт — «таньгинской / женщиной»" |
| а́таl-та́н̀ӈы | ckt | proposed |  |  | part of а́таl-та́н̀ӈы ӈа́ўт, translated "Chuvan woman", a name the tales give the black-beetle woman | "даже а́таl-та́н̀ӈы ӈа́ўт «чуванской женщиной»", the Chukchi tales' name for her |
| ӈа́ўт | ckt | proposed |  | чуванской женщиной |  | "даже а́таl-та́н̀ӈы ӈа́ўт «чуванской женщиной»" |
| э́тэl | ckt xcv | proposed |  | сифилисъ … національнымъ именемъ чуванцевъ | "syphilis" … "the national name of the Chuvans"; the disease is called by it, and a tale has a dying Chuvan woman curse her husband's kin with it | "сифилисъ назы- / вается именемъ э́тэl, т. е. національнымъ именемъ чуванцевъ" |
| а̂́ттын | ckt | proposed |  | песъ | "dog"; in the tales, a suitor at human camps | "Тюленчикъ (ме́мыlӄај) и песъ (а̂́ттын) выступаютъ" |
| тыкы́ђаӄ | ckt | proposed |  | морская крачка … одна изъ породъ мелкихъ морскихъ чаекъ | "sea tern" … "one of the kinds of small sea gulls" (Sterna hirundo after Kjellman); in the tales, the falcon's companion | "соколъ и морская крачка (тыкы́ђаӄ¹)", in the Chukchi tales |
| Каӈо́lђын | ckt | proposed |  | Большая морская птица, у русскихъ «тарбей» | "a large sea bird, called tarbey by the Russians"; in the tales, the chief of the birds' country, who takes a man's wife | "Каӈо́lђын является началь- / никомъ страны птицъ", bird of the Chukchi tale № 113 |
| Ме́тыӈо | ckt | proposed |  |  | a man's name: the hero of a tale, who lives among reindeer, foxes and wolves and is then returned to human society | "Въ замѣчательномъ разсказѣ о Ме́тыӈо описы- / вается" |
| ђеркыча́ўркын | ckt | proposed |  | уподобляться звѣрю |  | "Въ чукотскомъ языкѣ для такого состоянія существуетъ / особый глаголъ ђеркыча́ўркын" |
| вэ́ӄӓн | ckt kpy | proposed | Вэ́ӄӓн |  |  | "только приключенія одного изъ / «рыбныхъ товарищей», вэ́ӄӓн’а", in a Chukchi tale; aligned with The Chukchee (the stem Вэ́ӄӓн, as The Chukchee rules veˊqän) |
| а̂ӄӓlыlэ́тӄін | ckt | proposed | а̂ӄӓlыlэ́ткін |  |  | "сбивается уже на разсказъ / изъ разряда а̂ӄӓlыlэ́тӄін", a class of Chukchi tales |
| та́н̀ӈен-lѵ́мӈыl | ckt | proposed | Та́н̀ӈен-lѵ́мӈыl |  |  | "Эти сказки / такъ и называются «русскими» (та́н̀ӈен-lѵ́мӈыl)" |
| lые-та́н̀ӈыт | ckt | proposed | lе́е-та́н̀ӈыт |  |  | "а именно настоящими таньгами / (lые-та́н̀ӈыт) или коряками", the Chukchi term for the Koryak enemy |
| Lаwтыlыwа́lын | ckt | proposed |  | Кивающій головой |  | "Lаwтыlыwа́lын, — «Кивающій головой», постоянно является главнымъ э́рмэчын’омъ, / предводителемъ чукочъ" |
| А́мlу̂ | ckt | proposed |  | Костянолицый |  | "А́мlу̂ (Костянолицый) является побѣдителемъ надъ Кивающимъ" |
| Јыркытоwа́ðа̂н | ckt | proposed |  | Мягко-задый |  | "Јыркытоwа́ðа̂н (Мягко-задый)", a warrior in the Chukchi tale |
| Ајӈа́ырђын | ckt | proposed |  | Крикунъ | "Shouter"; a man's name: a strong and impatient hero of the war traditions | "Ајӈа́ырђын въ буквальномъ переводѣ «Крикунъ»", a hero of Chukchi war traditions |
| Нанкачһа́т | ckt | proposed | Нанкачђа́т |  |  | "Нанкачһа́т одѣтъ въ панцырь изъ лахтачной шкуры", a hero of Chukchi war traditions |
| Номва́ан | ckt | proposed |  |  | a river, in a war tale: a giant hero lies across it during the ice drift | "во время ледохода на рѣкѣ Номва́ан ложится поперекъ", in a Chukchi war tale |
| э́рмечыт | ckt | proposed |  |  | the plural of э́рмэчын: the champions named in the war traditions | "Имена другихъ э́рмечыт, упоминаемыхъ въ преданіяхъ" |
| Чы́мкыl | ckt | proposed |  |  | the name of one of four Chukchee strong men in a war tale | "Имена другихъ э́рмечыт, упоминаемыхъ въ преданіяхъ: Чы́мкыl" |
| Та́ве | ckt | proposed |  |  | a man's name: a huge strong man of the war traditions | "упоминаемыхъ въ преданіяхъ: Чы́мкыl, / Та́ве, Тэмэ́эрэч" |
| Тэмэ́эрэч | ckt | proposed |  |  | a man's name: a hero of the war traditions, at first a poor orphan rejected by everyone | "этихъ разсказовъ относятся къ Тэмэ́эрэч’у, / Та́lо, воспитаннику таньговъ" |
| пы́ӈыl | ckt | proposed |  | вѣсть | "tidings"; in the titles of creation tales and war traditions | "Ӓӄӓlыlэ́ткін пы́ӈыl называются вообще всѣ разсказы / изъ времени войнъ съ таньгами" |
| э́рмэчын | ckt | proposed |  | «болѣе сильный» … «силачъ, витязь; насильникъ, грабитель; хозяинъ, глава стойбища, человѣкъ, поставившій свой шатеръ впереди другихъ» | "stronger" … "strong man, champion; violent man, robber; master, head of a camp, a man who has pitched his tent in front of the others" | "э́рмэчын собственно «болѣе / сильный», Compar. отъ Adj. нэ́рмэӄін" |
| а́јван-чемча́кен | ckt | proposed |  | родственникомъ изъ айвановъ | "a relative from among the Aivans"; what the Reindeer Chukchi still call any relative in a maritime Chukchi settlement | "называютъ родственникомъ изъ айвановъ (а́јван-чемча́кен)" |
| Јӓку́ннін | ckt | proposed |  |  | the name of an iron-clad Russian in a tale who slaughters the Chukchee | "Чукчи даютъ имя Јӓку́ннін маіору Павлуцкому" |
| Ээӈэ́јву | ckt | proposed |  |  | a man's name: in a war tale, the man to whom Nuteviya the Chuvan comes to propose peace | "Тогда Нутэвія чуванецъ пришелъ къ Ээӈэ́јву", the Chukchi side of the peace ("не чукотская" marks the visitor's dress) |
| Кы́мыӄај | ckt | proposed |  | Камакая | "Kamakai" (printed in the genitive); a man's name: the Chukchi in whose name a certificate of admission to Russian subjecthood was issued in 1789 | "на имя чукчи Камакая (Кы́мыӄај)" |
| плати̂ | ru | proposed |  |  |  | "чтоб онаго тоена / сообезателствомъ сродомъ ево плати̂ Хамахая принимать", the Russian text of the 1789 билетъ |
| о̂тдавать | ru | proposed |  |  |  | "то о̂тдавать ему безо̂тговорочно", the Russian text of the 1789 билетъ |
| безо̂тговорочно | ru | proposed |  |  |  | Russian word in a Russian-language official document: "то о̂тдавать ему безо̂тговорочно" |
| XVII-го | ru | proposed |  |  |  | Russian ordinal with Roman numeral in the Russian commentary: "казаками въ концѣ XVII-го и началѣ XVIII-го" |
| XVIII-го | ru | proposed |  |  |  | Russian ordinal with Roman numeral in the Russian commentary: "въ концѣ XVII-го и началѣ XVIII-го" |
| Ѡктября | ru | proposed |  |  |  | date of a Russian official document: "Ѡктября м҃ц дванадес дня 1791 года" |
| м҃ц | ru | proposed |  |  |  | Russian abbreviation (mesiats) in the document's date: "Ѡктября м҃ц дванадес дня 1791 года" |
| кавра́lыт | ckt | proposed |  | кружащіе, бродяги |  | "Люди, отправляющіеся изъ приморскихъ чукотскихъ по- / селковъ"; "чукотскимъ торговцамъ и путе- / шественникамъ (кавра́lыт)" |
| Lо́lђыlын | ckt | proposed |  |  | a giant's name: he lives across the sea and is so big that he carries stranded seamen over it in the thumb of his mitten | giant in Chukchi tale No. 62, name heads it: "Lо́lђыlын lѵ́мӈыl. О Lо́lђыlын’ѣ сказка." |
| е́wђанте | ckt | proposed |  | заговоры | "incantations": verbal formulas believed to act supernaturally on the outer world | "у чукочъ существуютъ еще многочисленные заговоры е́wђанте" |
| еwђа́нвыткөlын | ckt | proposed |  | заклинатель | "conjurer", the one who performs an incantation | incantation-maker in the Chukchi commentary: "еwђа́нвыткөlын (заклинатель) разыгрываетъ цѣлое драмати-" |
| Кэlэ́ну | ckt | proposed | кэlэ́ну |  |  | "Заговоры имѣютъ въ чукотской / жизни весьма обширное распространеніе"; "возвращающагося Кэlэ́ну (въ видѣ Кэ́lє)" |
| ным-ту́мђын | ckt | proposed | нымту́мђын |  |  | in the account of Chukchi incantations: "бѣдный ным-ту́мђын (зависимый сосѣдъ)" |
| эјһуlэ́ткє̆lін | ckt | proposed |  |  | part of эјһуlэ́ткє̆lін еwђа́н̀вук, in a poor neighbour's plea that he does not know how to act by incantations | in the account of Chukchi incantations: "говорами (эјһуlэ́ткє̆lін еwђа́н̀вук)" |
| еwђа́н̀вук | ckt | proposed |  |  | part of эјһуlэ́ткє̆lін еwђа́н̀вук, in a poor neighbour's plea that he does not know how to act by incantations | in the account of Chukchi incantations: "говорами (эјһуlэ́ткє̆lін еwђа́н̀вук)" |
| кэ́јміткін | ckt | proposed |  |  | in the title of incantation No. 39, Кэ́јміткін е́wђан, which is headed as an incantation guarding infants | "наиболѣе дѣйствительными чукчи"; "считали №№ 1, 33 и 41. Заговоръ кэ́јміткін" |
| ва́ырђу-wе́т̀һаw | ckt | proposed |  | Пословицъ | "proverbs" (printed in the genitive plural) | "По- / словицъ ва́ырђу-wе́т̀һаw тоже мало" |
| пѐч | ckt | proposed |  |  |  | first half of a term split over the line, on Chukchi singing: "такъ называемое горлохрипѣніе пѐч / -ајӈа́ырђын" |
| ајӈа́ырђын | ckt | proposed |  |  |  | second half of the same term: "такъ называемое горлохрипѣніе пѐч / -ајӈа́ырђын" |
| Коwlа́јӈын | ckt | proposed | коwlа́јӈын |  |  | words sung in the Chukchi throat-rattling: "Коwlа́јӈын пі̀ч-эјӈэ́і̂, рыпэ́т lѵ́мӈа lеlанто́е̂" |
| пі̀ч-эјӈэ́і̂ | ckt | proposed |  |  | a word of the line sung in throat-rattling, translated only as a whole: "The crooked one rattled in his throat until the eye came out again" | words sung in the Chukchi throat-rattling: "Коwlа́јӈын пі̀ч-эјӈэ́і̂, рыпэ́т lѵ́мӈа" |
| рыпэ́т | ckt | proposed |  |  | a word of the line sung in throat-rattling, translated only as a whole: "The crooked one rattled in his throat until the eye came out again" | words sung in the Chukchi throat-rattling: "пі̀ч-эјӈэ́і̂, рыпэ́т lѵ́мӈа lеlанто́е̂" |
| lѵ́мӈа | ckt | proposed |  |  | part of the exclamation рэ́ӄу lѵ́мӈа, literally "why again", used in the sense of "thank God! excellent!" | "рэ́ӄу lѵ́мӈа — буквально «зачѣмъ опять»"; in the Chukchi texts and songs |
| lеlанто́е̂ | ckt | proposed |  |  | a word of the line sung in throat-rattling, translated only as a whole: "The crooked one rattled in his throat until the eye came out again" | words sung in the Chukchi throat-rattling: "рыпэ́т lѵ́мӈа lеlанто́е̂" |
| коwlа́јӈын | ckt | proposed |  | кривой |  | in the same Chukchi song: "слово коwlа́јӈын — «кривой»" |
| ваlвы́јӈын | ckt | proposed |  | воронъ |  | in the same Chukchi song: "или ваlвы́јӈын — «воронъ»" |
| Һу́нӓ | ckt | proposed |  |  | a word of a dance refrain, Һу́нӓ ва́ј, followed by words translated "Truly so, truly so! I have become boneless!" | Chukchi dance refrain: "обыкновенно припѣваютъ: Һу́нӓ ва́ј, һу́нӓ ва́ј!" |
| ва́ј | ckt | proposed |  |  | in a Chukchi dance refrain; the phrase with һу́нӓ is translated "right so, right so!" | Chukchi dance refrain: "припѣваютъ: Һу́нӓ ва́ј, һу́нӓ ва́ј! эты́мкэ" |
| һу́нӓ | ckt | proposed |  |  | in a Chukchi dance refrain; the phrase with ва́ј is translated "right so, right so!" | Chukchi dance refrain: "Һу́нӓ ва́ј, һу́нӓ ва́ј!" |
| эты́мкэ | ckt | proposed |  |  | in a dance refrain: with тынэ́lђӓ̂к it is translated "I have become without bones" | Chukchi dance refrain: "һу́нӓ ва́ј! эты́мкэ тынэ́lђӓ̂к!" |
| тынэ́lђӓ̂к | ckt | proposed |  |  | in the dance refrain "I have become without bones", and in the formula of a beaten man asking to be killed, "if I have become a wild reindeer (game) to you" | "какъ это постоянно встрѣчается въ чукотскихъ сказкахъ"; "чэ́ӈэт ыlвэ́ну тынэ́lђӓ̂к" |
| Ӄааlва̀т-е́wђан | ckt | proposed |  | Заговоръ о прирученіи дикаго оленя | "a charm for taming a wild reindeer"; heads the Chukchi text of an incantation | title of Chukchi incantation No. 43, discussed in its notes: "Ӄааlва̀т-е́wђан сравнить № 1" |
| кырӈа̀т-е́wђан | ckt | proposed |  |  | in the Chukchi title of an incantation, whose Russian heading reads "a charm for making wild reindeer domestic. A bull charm" | title line of Chukchi incantation No. 1: "Ӄааlва̀т-е́wђан, кырӈа̀т-е́wђан е́ўрым." |
| е́ўрым | ckt | proposed |  |  | in the Chukchi title of an incantation, whose Russian heading reads "a charm for making wild reindeer domestic. A bull charm" | title line of Chukchi incantation No. 1: "кырӈа̀т-е́wђан е́ўрым" |
| Ајӈан̀ва́та | ckt | proposed | Ајӈан̀ва́т |  |  | "Записано отъ чукчи Ајӈан̀ва́та весною 1897 года" |
| попо́кальгынъ | ckt | proposed | попо́каlђын |  |  | in a Chukchi incantation's ritual: "корешокъ / „попо́кальгынъ‘ или что-нибудь, корень дикаго щавеля" |
| тэткэ́јуӈ | ckt | proposed |  | жизненная животная сила |  | note to a Chukchi incantation: "тэткэ́јуӈ «жизненная животная сила»; это слово старинное" |
| кэlі́lы | ckt | proposed |  | книжка |  | "У оленныхъ чукочъ"; "кэlі́lы «книжка» (третій желудокъ оленя)" |
| а́таl-ве́н-ӄор | ckt | proposed |  | чуванская выученная важенка |  | Chukchi compound for a Chuvan-trained doe: "а́таl-ве́н-ӄор собственно «чуванская выученная важенка»" |
| тӈа́ырђын | ckt | proposed |  | разсвѣтъ |  | note to a Chukchi incantation: "тӈа́ырђын «раз- / свѣтъ» является однимъ изъ главныхъ божествъ" |
| је̂-чыӈа́тірђын | ckt | proposed |  | расщелина небесной тверди |  | note to a Chukchi incantation: "је̂-чыӈа́тірђын «расщелина небесной тверди»" |
| тӈэ́с̧ӄӓн | ckt | proposed |  | верхняя часть разсвѣта |  | note to a Chukchi incantation: "тӈэ́с̧ӄӓн «верхняя часть разсвѣта»; это слово употребляется" |
| ја́нра-је̂́н | ckt | proposed |  | нижній слой тучъ |  | note to a Chukchi incantation: "ја́нра-је̂́н «нижній слой тучъ», единственно видимый намъ" |
| тыны́lӄоӄ | ckt | proposed |  |  | a word used only in incantations, whose meaning no one could explain to the author; in form a first supine | note to a Chukchi incantation: "Слово тыны́lӄоӄ употребляется исключительно въ заговорахъ" |
| эвічуу́ррыкӓ | ckt | proposed |  | съ невидящими ушами |  | note to a Chukchi incantation: "эвічуу́ррыкӓ собственно «съ невидящими ушами»" |
| ђынө̀н-капо́урђын | ckt | proposed |  | средина макушки неба |  | note to a Chukchi incantation: "ђынө̀н-капо́урђын «средина макушки неба»" |
| унп-э́ӈэр | ckt | proposed |  | Звѣзда съ воткнутымъ коломъ … Полярная Звѣзда | "the star with a stake driven into it", the Pole Star, held to be the dwelling of the creator of the world | note to a Chukchi incantation: "Звѣзда съ воткнутымъ коломъ (унп-э́ӈэр)" |
| тенантө́мӈы | ckt | proposed |  | творца міра | "of the creator of the world", who is held to dwell in the Pole Star | note to a Chukchi incantation: "мѣстопребываніемъ творца міра (тенантө́мӈы)" |
| таlа́ӄун | ckt | proposed |  | ударяющій камень |  | note to a Chukchi incantation: "таlа́ӄун «ударяющій камень», составляющій принадлежность" |
| э́јвэј | ckt | proposed |  | толстый развилокъ дерева |  | note to a Chukchi incantation: "э́јвэј «толстый развилокъ дерева»" |
| тэ́нтіlын | ckt | proposed |  |  | the word in an incantation on which its first part ends, before the account of the slaughter | word of the Chukchi incantation's text: "На словѣ тэ́нтіlын (стр. / 24) первая часть заговора кончается" |
| ӈычва́ј | ckt | proposed |  | запахъ дыма |  | note to a Chukchi incantation: "ӈычва́ј «запахъ дыма», употребляется только въ заговорахъ" |
| ђы́рыӈок | ckt | proposed |  | передъ бросаніемъ аркана |  | note to a Chukchi incantation: "ђы́рыӈок «передъ бросаніемъ аркана»" |
| рэ́ттэм | ckt | proposed |  | наружная оболочка шатра |  | Chukchi term, set against the Russian Kolyma word: "рэ́ттэм (ратта́мычһын) «наружная оболочка шатра», у рус- / скихъ на Колымѣ «чумъ»" |
| ратта́мычһын | ckt | proposed |  | наружная оболочка шатра | "the outer covering of the tent" | Chukchi term, set against the Russian Kolyma word: "рэ́ттэм (ратта́мычһын) «наружная оболочка шатра»" |
| ӄӓ́твінӓ | ckt | proposed |  |  | an implement used in the rite of an incantation, here made with a spatula-like widening on the blunt end, like the spoon for catching blood porridge | note to a Chukchi incantation: "Въ данномъ случаѣ ӄӓ́твінӓ дѣлается" |
| пу́рір | ckt | proposed |  | ремень, обходящій вокругъ шатра на высотѣ человѣческаго плеча | "a strap running round the tent at the height of a man's shoulder"; draught reindeer are often tied to it | note to a Chukchi incantation: "пу́рір «ремень, обходящій вокругъ шатра" |
| ныӄамlе́lојпѵӄен | ckt | proposed |  |  | a word from ӄэмlі́lун "woman's overall garment", which is hung with tassels and must be worn by a woman taking part in rites | note to a Chukchi incantation: "ныӄамlе́lојпѵӄен отъ ӄэмlі́lун «женскій балахонъ»" |
| ӄэмlі́lун | ckt | proposed |  | женскій балахонъ |  | note to a Chukchi incantation: "отъ ӄэмlі́lун «женскій балахонъ», украшен-" |
| ӄор-ачо́оlђын | ckt | proposed |  | оленій мочепріемникъ |  | note to a Chukchi incantation: "ӄор-ачо́оlђын «оленій мочепріемникъ»" |
| вэріwрі́lӄӓіl | ckt | proposed |  | листокваша |  | note to a Chukchi incantation: "вэріwрі́lӄӓіl «листокваша», тальничные листья, заквашенные" |
| мыјмы́ђlыӈын | ckt | proposed |  | съѣдобный корень, родъ дикого щавеля | "an edible root, a kind of wild sorrel" | note to a Chukchi incantation: "мыјмы́ђlыӈын — тоже съѣдобный корень, родъ дикого ща-" |
| па́мпыч | ckt | proposed |  | небольшая кисточка изъ клочка шкуры, снятой съ оленьяго подгривка | "a small tassel from a tuft of hide taken from under a reindeer's mane"; sewn on under the arms after a wild reindeer is killed | note to a Chukchi incantation: "па́мпыч «небольшая кисточка изъ клочка шкуры" |
| Lѵ́мӈыl | ckt | proposed |  | Сказка | "tale"; heads the titles of Chukchi tales | heading of Chukchi tales, Chukchi word for tale: "Lѵ́мӈыl. Ђа́е̂lђа ӈі́рӓӄ." |
| Ђа́е̂lђа | ckt | proposed |  |  | in the tale title Ђа́е̂lђа ӈі́рӓӄ, rendered "two cousins" | title of a Chukchi tale: "Lѵ́мӈыl. Ђа́е̂lђа ӈі́рӓӄ." |
| ӈі́рӓӄ | ckt | proposed |  |  | in the titles of tales, rendered "two cousins" and "two comrades" | titles of Chukchi tales: "Ђэ́ічэмэ ӈі́рӓӄ. Двое съ двоюроднымъ братомъ." |
| Кыітэ́ђына | ckt | proposed |  |  | a man's name: a Chukchi from whom tales were written down in spring 1897 | "Записано отъ чукчи Кыітэ́ђына весной 1897 г." |
| тэ́ђрінэ́ | ckt | proposed |  | метательныя копья для промысла тюленей и моржей | "throwing spears for hunting seal and walrus"; a kind distinct from і̂́ннэпін | note to a Chukchi tale: "тэ́ђрінэ́ и і̂́ннэпін — различнаго вида метательныя копья" |
| і̂́ннэпін | ckt | proposed |  | метательныя копья для промысла тюленей и моржей | "throwing spears for hunting seal and walrus"; a kind distinct from тэ́ђрінэ́; in a seal-hunting text, the name of the wooden shaft | note to a Chukchi tale: "Деревянное древко по имени і̂́ннэпін" |
| чэру́нэ | ckt | proposed |  | крюкъ, укрѣпленный на длинномъ ратовищѣ, употребляемый для доставанія убитаго тюленя изъ проруби | "a hook fixed on a long shaft, used to get a killed seal out of the ice hole" | note to a Chukchi tale: "чэру́нэ — крюкъ, укрѣпленный на длинномъ ратовищѣ" |
| у́нэl | ckt | proposed |  | тюлень лахтакъ |  | note to a Chukchi tale: "у́нэl (у́нэр) «тюлень лахтакъ»" |
| у́нэр | ckt | proposed |  | тюлень лахтакъ | "bearded seal" (the page adds Phoca barbata); a variant of у́нэl | variant given in the same note: "у́нэl (у́нэр) «тюлень лахтакъ»" |
| пэwра̀-ме́мыlӄај | ckt | proposed |  | мелкая порода тюленя, составляющая главный предметъ промысла приморскихъ чукочъ | "a small kind of seal that is the chief object of the Maritime Chukchee's hunting" | "пэwра̀-ме́мыlӄај — мелкая порода тюленя"; "предметъ промысла приморскихъ чукочъ" |
| пэ́нін | ckt | proposed |  |  | a word of tale No. 2, quoted with тірву́ӈыlын at the head of a note that one of the hunters had to stay at home to repair the weapons | note to a Chukchi tale: "пэ́нін тірву́ӈыlын. Характерно, что одинъ изъ промышлен-" |
| тірву́ӈыlын | ckt | proposed |  |  | a word of tale No. 2, quoted after пэ́нін at the head of a note that one of the hunters had to stay at home to repair the weapons | note to a Chukchi tale: "пэ́нін тірву́ӈыlын. Характерно, что одинъ изъ промышлен-" |
| јо́а | ckt | proposed |  |  | a word of tale No. 2, quoted with нінэнlэ́ӄӓэт at the head of a note on the Maritime Chukchee going out to hunt in light skin kayaks | note to a Chukchi tale: "јо́а нінэнlэ́ӄӓэт. Приморскіе чукчи выѣзжаютъ на промыселъ" |
| нінэнlэ́ӄӓэт | ckt | proposed |  |  | a word of tale No. 2, quoted after јо́а at the head of a note on the Maritime Chukchee going out to hunt in light skin kayaks | note to a Chukchi tale: "јо́а нінэнlэ́ӄӓэт. Приморскіе чукчи выѣзжаютъ" |
| рыђынтэwэ́эркын | ckt | proposed |  | обратить въ бѣгство |  | note to a Chukchi tale: "рыђынтэwэ́эркын собственно «обратить въ бѣгство»" |
| тыlв-а́керкє̆lен | ckt | proposed |  |  | a word of tale No. 2, heading a note on how the Chukchee, warmed by hard work such as paddling, strip off their upper clothing | note to a Chukchi tale: "тыlв-а́керкє̆lен. Чукчи вообще легко разогрѣваются" |
| ја́јвач-ва́ырђын | ckt | proposed |  | сострадательное бытіе |  | "ја́јвач-ва́ырђын «сострадательное бытіе»: чукчи даютъ боже-" |
| ӈа́рђынен | ckt | proposed |  | вселенная |  | "различныя неопредѣленныя названія, напр. ӈа́рђынен «вселенная»" |
| кынта-ва́ырђын | ckt | proposed |  | удачливое бытіе |  | among the Chukchi names for divine power: "кынта-ва́ырђын «удачливое бытіе»" |
| туттымі́lђыӈђі̂ | ckt | proposed |  | сдѣлалъ деревянное огниво |  | "туттымі́lђыӈђі̂ «сдѣлалъ деревянное огниво». Чукотскій" |
| ђата́ронlен | ckt | proposed |  |  | from "ђата́ронlен ѵм, ђата́ранlен", rendered together as "made the sleeping-tent and made the tent" | note to a Chukchi tale: "ђата́ронlен ѵм, ђата́ранlен «сдѣлалъ пологъ и сдѣлалъ / шатеръ»" |
| ѵм | ckt | proposed |  |  |  | particle in Chukchi sentences from the tales: "ӄу́тті ветча́ркыт ѵм «другіе же стоятъ»" |
| ђата́ранlен | ckt | proposed |  | сдѣлалъ пологъ и сдѣлалъ шатеръ |  | note to a Chukchi tale: "ђата́ранlен «сдѣлалъ пологъ и сдѣлалъ / шатеръ»" |
| јоро́ӈы | ckt | proposed |  | внутренняя спальная палатка |  | "јоро́ӈы «внутренняя спальная палатка», у русскихъ колымчанъ «пологъ»"; "помѣщеніе чукотской спальной палатки" |
| јара́ӈы | ckt | proposed |  | наружный шатеръ |  | Chukchi term against the Russian Kolyma word: "јара́ӈы «наружный шатеръ», у русскихъ колымчанъ «руйта»" |
| ӈэ́ђчӓӄӓн | ckt | proposed |  | верхняя часть, верхняя площадка скалы |  | note to a Chukchi tale: "ӈэ́ђчӓӄӓн «верхняя часть, верхняя площадка скалы»" |
| кы́ткыт | ckt | proposed |  | первая часть лѣта |  | season name in the note to a Chukchi tale: "кы́ткыт «первая часть лѣта», отъ вскрытія рѣкъ" |
| а́нон | ckt | proposed |  | вторая часть лѣта |  | season name in the note to a Chukchi tale: "а́нон «вторая часть лѣта», отъ размноженія комаровъ" |
| э́lээl | ckt | proposed |  | все лѣто вообще | "the whole summer in general" | season name in the note to a Chukchi tale: "э́lээl — все лѣто вообще" |
| ђыну̀н-эlэ́к | ckt | proposed |  | въ срединѣ лѣта |  | season name in the note to a Chukchi tale: "ђыну̀н-эlэ́к «въ срединѣ лѣта»" |
| а́нок | ckt | proposed |  | во время второго лѣта | "during the second summer"; a season name in the Chukchee reckoning of the year by seasons | season name in the Chukchi commentary: "8) а́нок «во время второго лѣта»" |
| Аӈа̀ӈ-аа́чек | ckt | proposed |  |  | from the title of a Chukchee tale, "Аӈа̀ӈ-аа́чек ђаӈа́ўlкӓlма", rendered as "The young shaman and his bride" | title of a Chukchi tale: "Lѵ́мӈыl. Аӈа̀ӈ-аа́чек ђаӈа́ўlкӓlма." |
| ђаӈа́ўlкӓlма | ckt | proposed |  |  | from the title of a Chukchee tale, "Аӈа̀ӈ-аа́чек ђаӈа́ўlкӓlма", rendered as "The young shaman and his bride" | title of a Chukchi tale: "Аӈа̀ӈ-аа́чек ђаӈа́ўlкӓlма." |
| ӈаwунјыра́wма | ckt | proposed |  | Во время женопомазанья | "during the anointing of the wife"; the Chukchee marriage rite of anointing with sacrificial blood | "ӈаwунјыра́wма. Во время женопомазанья. Чукотскій брачный" |
| іlу́ткуlын | ckt | proposed |  |  | a word of tale No. 3, which the note explains by іlу́ткуркын, "to beat the drum and sing the ritual chants" | note to a Chukchi tale: "іlу́ткуlын. Собственно іlу́ткуркын значитъ «стучать въ бубенъ" |
| іlу́ткуркын | ckt | proposed |  | стучать въ бубенъ и пѣть обрядовые напѣвы; совершать обрядовое служеніе | "to beat the drum and sing ritual chants; to perform the ritual service", a duty of all Chukchee on the family drum | note to a Chukchi tale: "Собственно іlу́ткуркын значитъ «стучать въ бубенъ" |
| єlөткө́ырђын | ckt | proposed |  |  | the drum performance of the young shaman in tale No. 3, more exactly аӈа̀ӈ-еlөткө́ырђын: a true shaman's act, unlike the family drum service | "является уже настоящимъ шаманскимъ дѣйствіемъ"; Chukchi tale, commentary |
| ђыч | ckt | proposed |  | эхъ! |  | "ободрять шамана сочувственными откликами" |
| ӄа́јвє | ckt | proposed |  | правда! |  | "ободрять шамана сочувственными откликами" |
| емӈо́lык | ckt | proposed |  | точно такъ! |  | "ободрять шамана сочувственными откликами" |
| пыlе́ўрым | ckt | proposed |  | давай Богъ! | "God grant it!"; an expression wishing good luck | "здѣсь и раньше переведено: «давай Богъ!»" |
| ђыну̀н-нутэ́кін | ckt | proposed |  | происходящій изъ срединной земли | "coming from the middle land" | "происходящій изъ срединной земли" |
| ђыну̀н | ckt | proposed |  |  |  | "называется центральная часть чукотской территоріи" |
| ну́тэнут | ckt | proposed | Ну́тэнут |  |  | "называется центральная часть чукотской территоріи" |
| і́ўlы-ђіlі́lын | ckt | proposed |  | ищущій мочу |  | "«ищущій мочу» (вокругъ стойбища)" |
| јімђумђэ́эркын | ckt | proposed |  | чувствовать страхъ передъ чѣмъ либо сверхъ-естественнымъ | "to feel fear before something supernatural" | "чувствовать страхъ передъ чѣмъ либо" |
| ан̀ӈа́аркын | ckt | proposed |  | погружаться |  | "Когда шаманъ во время шаман- / скаго дѣйствія впадаетъ въ столбнякъ" |
| уwе́ђђырђын | ckt | proposed |  | душа |  | "чукчи не имѣютъ представленія о какой-нибудь другой душѣ" |
| уwі́к | ckt | proposed |  | тѣло, туловище |  | "Замѣчательно что это слово"; in the Chukchi commentary on "чукчи не имѣютъ представленія" |
| Уwі́ріт | ckt | proposed |  | души | "souls"; the bodily soul, no bigger than a gnat, of which each person has five or six and which evil spirits steal and eat | "чукчи не имѣютъ представленія о какой-нибудь другой душѣ" |
| нымтака́чһын | ckt | proposed |  | житель сосѣдняго. стойбища |  | "Чукотскія / стойбища расположены на разстояніи" |
| мы̆на̂lа̂ра́нтомык | ckt | proposed |  | сдѣлаемъ «выходъ скуки» | "let us make a 'going-out of boredom'"; said of the visit to the father-in-law a few days after a marriage | "сдѣлаемъ «выходъ скуки»"; Chukchi marriage custom in the commentary |
| прэ́рэм | ckt | proposed |  | круглые колобки изъ тертаго мяса, смѣшаннаго съ саломъ и съѣдобными кореньями | "round balls of pounded meat mixed with fat and edible roots", brought to the father-in-law's after a marriage | "круглые колобки изъ тертаго мяса" |
| манаӈа́аркын | ckt | proposed |  |  | set at the end of the sentence on the feast at the father-in-law's, often accompanied by races; the page does not say which of these it names | "устраивается пиръ, нерѣдко сопровождаемый скачками" |
| ӈэlӄі́wкӓ̂т | ckt | proposed |  | усѣлись верхомъ |  | "На чукотскую ѣздовую нарту / приходится садиться верхомъ" |
| ӓ̂с̧ӄэ́ку | ckt | proposed |  | яловая важенка |  | "Чукчи очень цѣнятъ" |
| lэwміlэ́ӈіт | ckt | proposed |  | дружные между собою |  | "собственно «дружные между собою»" |
| еlђа́тте | ckt | proposed |  | бѣлые олени |  | "«бѣлые олени», которые считаются самыми красивыми" |
| ја́нр̌а-качађе́неw | ckt | proposed |  | собраніе особыхъ духовъ |  | "«собраніе особыхъ духовъ»"; spirits of the shaman in the Chukchi tale |
| ја́нр̌а | ckt | proposed |  |  |  | "духи, вызываемые шаманомъ и подвластные ему. Они называются также" |
| ӄоlе́т | ckt | proposed |  | особые голоса |  | "потому что шаманъ обыкновенно вызываетъ ихъ" |
| му́уlӄӓтјӓ̂т | ckt | proposed |  | ушли кочевымъ поѣздомъ, ушли обозомъ |  | "Чу- / котскій обозъ очень грузенъ" |
| Lы́е-пы́ӈыl | ckt | proposed |  | Разсказъ (буквально: правдивая вѣсть) | "Story (literally: true tidings)"; the heading of a Chukchee tale | "Отдѣльнымъ (единственнымъ) поселеніемъ живетъ оленеводъ"; heading of a Chukchi tale in the «Разсказъ» section |
| туlэ́эркын | ckt | proposed |  | красть |  | "«красть», также «совершать тайныя пре- / ступленія»" |
| е́wђан | ckt | proposed |  | заговоръ | "incantation": a set verbal formula, often with actions, meant to act directly on a person or thing | "у чукочъ существуютъ еще многочисленные заговоры" |
| у́јwеlті | ckt | proposed |  | порчи, чары | "hexes, charms"; directed only to evil | "у чукочъ существуютъ еще многочисленные заговоры" |
| таӈ-е́wђан | ckt | proposed |  |  | a name, beside кынта̀-е́wђан, for the incantations directed to good, which are most of them | "Большая часть загово- / ровъ направлена ко благу" |
| кынта̀-е́wђан | ckt | proposed |  |  | a name, beside таӈ-е́wђан, for the incantations directed to good, which are most of them | "Большая часть загово- / ровъ направлена ко благу" |
| ојва́чірђ-ыlва́чһын | ckt | proposed |  |  | the note's example of a hex in tale No. 4: it caused the death of the youngest of the avenging brothers | "послужившій причиной смерти младшаго изъ / братьевъ мстителей"; in the commentary on Chukchi "заговоры" |
| ђіуlэ̀р-рэ́мкын | ckt | proposed |  | знающіе люди |  | "«знающіе люди», но въ тоже время они могутъ и не быть" |
| ђіоlа̀т-ва́рат | ckt | proposed |  |  | used beside ђіуlэ̀р-рэ́мкын, "knowing people", of families and whole neighbourhoods that own powerful incantations and hexes | "считаются поголовно многія семьи" |
| пі́lђы-lві́нін | ckt | proposed |  | перерѣзалъ горло |  | "При погребеніи обыкновенно / перерѣзываютъ горло трупа" |
| кэ́lє | ckt | proposed |  | злого духа | "of an evil spirit"; the form in which a dead man may come back to torment the living, unless the corpse's throat is cut | "явиться обратно въ / видѣ злого духа" |
| каа́јпу | ckt | proposed |  |  | from the phrase "каа́јпу ӓ̂lо́ ђаlа́јвөӈӈоlен", rendered as "began to walk by the herd in the daytime" | "«при стадѣ началъ днемъ ходить»" |
| ӓ̂lо́ | ckt | proposed |  |  | from the phrase "каа́јпу ӓ̂lо́ ђаlа́јвөӈӈоlен", rendered as "began to walk by the herd in the daytime" | "«при стадѣ началъ днемъ ходить»"; Chukchi herding, commentary |
| ђаlа́јвөӈӈоlен | ckt | proposed |  |  | from the phrase "каа́јпу ӓ̂lо́ ђаlа́јвөӈӈоlен", rendered as "began to walk by the herd in the daytime" | "«при стадѣ началъ днемъ ходить»"; phrase from the Chukchi text |
| у́рэ-јы́lӄӓlын | ckt | proposed |  | долго спящій |  | "Мщеніе за кровь является не- / пререкаемой обязанностью" |
| інэтві́ркын | ckt | proposed |  | пріобрѣтать проворство |  | "существуетъ общее выраженіе" |
| ы̆ры́ткуркын | ckt | proposed |  | стрѣлять изъ лука |  | "У оленныхъ чукочъ, въ / особенности у тѣхъ" |
| а́јваl-нө́танӄач | ckt | proposed |  | къ (восточной) навѣтренной сторонѣ |  | "для востока и запада употребляются слова" |
| а́јваl | ckt | proposed |  | направленіе по вѣтру |  | "для востока и запада употребляются слова" |
| э́јђыс̧ӄӓн | ckt | proposed |  | направленіе противъ вѣтра |  | "для востока и запада употребляются слова" |
| э́јђыс̧ӄӓ | ckt | proposed |  |  | the first part of э́јђыс̧ӄӓ-рэ́мкын, broken at the page end: the name for the Chukchee living west of the Kolyma River | "чукчи, живущіе къ западу отъ р. Колымы, называются" |
| рэ́мкын | ckt | proposed |  |  | the second member of compound names for groups of people, as э́јђыс̧ӄӓ-рэ́мкын; also in нуwапа́ӄөӄен рэ́мкын, rendered as "the people eat fly-agaric" | "«ѣдятъ мухоморъ люди»"; also "чукчи, уже живущіе къ востоку отъ" |
| а́јвар-ра́мӄын | ckt | proposed |  | чукчи, уже живущіе къ востоку отъ ђыну̀н-ну́тенут за р. Чауномъ | "the Chukchee already living east of the central land, beyond the Chaun River" | "называются чукчи, уже живущіе къ востоку отъ" |
| ђыну̀н-ну́тенут | ckt | proposed |  |  | the central part of Chukchee territory, the same name as ђыну̀н-ну́тэнут | "чукчи, уже живущіе къ востоку отъ" |
| мэ́јӈы-мѵ́ђ-нымык | ckt | proposed |  | въ большомъ скопленіи жительствъ |  | "«въ большомъ скопленіи жительствъ»" |
| ны́мным | ckt | proposed |  | каждое отдѣльное чукотское стойбище | "each separate Chukchee camp", whether of one tent or of ten | "каждое отдѣльное чукотское стойбище" |
| ны́мнымыт | ckt | proposed |  | жители стойбища | "the inhabitants of a camp"; also the plural of ны́мным, "camp" | "оленные чукчи вообще разселяются группами" |
| ђара́нтоlен | ckt | proposed |  |  | from "ђара́нтоlен, ђамытка́реłен", rendered together as "left the winter camp, went for blubber" | "«съ зимовья вышелъ, пошелъ за / ворванью»"; Chukchi herders' year |
| ђамытка́реłен | ckt | proposed |  | съ зимовья вышелъ, пошелъ за ворванью |  | "Зимою вообще чукчи кочуютъ мало" |
| ранто́ркын | ckt | proposed |  | выйти изъ жилья |  | "Такія торговыя поѣздки обозначаются / словомъ" |
| Ранто́урђын | ckt | proposed |  |  | the spring trading journey or party that goes to the Russians' fair or to the settled Chukchee; the note gives ранто́ркын as "to go out of the dwelling" | "на / ярмарку къ русскимъ или къ сидячимъ чукчамъ" |
| эм-уwі́кыт | ckt | proposed |  | только собственное тѣло, безъ шатра |  | "Оленные чукчи предпринимаютъ далекія поѣздки" |
| э́łэ | ckt | proposed |  |  | the first word of phrases rendered as "without a tent", "they do not rub with alder" and "they hardly kill reindeer for him" | "бѣдные сосѣди"; also "Оленные чукчи предпринимаютъ далекія поѣздки" and "При выдѣлываніи оленьихъ / шкуръ" |
| ђаа́рама | ckt | proposed |  |  | from the phrase "эм-уwі́кыт, э́łэ ђаа́рама", rendered as "only one's own body, without a tent" | "Оленные чукчи предпринимаютъ далекія поѣздки" |
| реlаӄатвоо́чһын | ckt | proposed |  | котомка, носимая на спинѣ въ видѣ ранца |  | "«котомка, носимая на спинѣ въ видѣ ранца»" |
| lі́ӈыlын | ckt | proposed |  | мститель |  | "«человѣкъ, имѣющій мужество». Отъ того же корня" |
| lі́нlіӈ | ckt | proposed |  | сердце, мужество |  | "«человѣкъ, имѣющій мужество». Отъ того же корня" |
| чі́нјырын | ckt | proposed |  | родъ |  | "«собраніе тѣхъ, за кого нужно мстить»" |
| ђынө̀н-понта́с̧ӄӓн | ckt | proposed |  | средина печени | "the middle of the liver" | "ђынө̀н-понта́с̧ӄӓн — «средина печени»"; commentary on a Chukchi text |
| понта́с̧ӄӓн | ckt | proposed |  | нижняя часть груди, лежащая противъ печени | "the lower part of the chest, opposite the liver"; a further sense the note gives for the word | "вается также нижняя часть груди, лежащая противъ печени" |
| тыђареlа́е̂ | ckt | proposed |  | кинулся съ раной въ сторону |  | "«кинулся съ раной въ сторону»" |
| тыђа | ckt | proposed |  |  | the first root of тыђареlа́е̂, "rushed aside wounded"; its origin is unclear | "этого составнаго слова тыђа неяснаго происхожденія" |
| ріlэ | ckt | proposed |  |  | the second root of тыђареlа́е̂ "rushed aside wounded", from the irregular verb ірэ́ркын "to run fast" | "этого составнаго слова тыђа неяснаго происхожденія; второй"; root of a word of the Chukchi text |
| ірэ́ркын | ckt | proposed |  | быстро бѣжать |  | "второй ріlэ отъ неправ. глаг." |
| lө̂́wты | ckt | proposed |  |  | with lіlэ́пђі̂ a pleonasm translated "looking, looks" | "встрѣчаются въ чукотскомъ языкѣ" |
| lіlэ́пђі̂ | ckt | proposed |  |  | with lө̂́wты a pleonasm translated "looking, looks" | "встрѣчаются въ чукотскомъ языкѣ" |
| ваlо́ма | ckt | proposed |  |  | with ваlо́мыркын a pleonasm translated "hearing, hears" | "встрѣчаются въ чукотскомъ языкѣ, напр." |
| ваlо́мыркын | ckt | proposed |  |  | with ваlо́ма a pleonasm translated "hearing, hears" | "встрѣчаются въ чукотскомъ языкѣ, напр." |
| ыlвыlу́ | ckt | proposed |  | дикій олень |  | "какъ это постоянно встрѣчается въ чукотскихъ сказкахъ" |
| ђы́ннік | ckt | proposed |  | дичь |  | "какъ это постоянно встрѣчается въ чукотскихъ сказкахъ" |
| чэ́ӈэт | ckt | proposed |  |  | opens a tale formula by which a beaten man asks to be killed, "if I have become a wild reindeer (game) to you" | "произноситъ условленную формулу"; formula in "въ чукотскихъ сказкахъ" |
| ыlвэ́ну | ckt | proposed |  |  | in the formula by which a beaten man or fugitive asks to be killed, "if I have become a wild reindeer to you" | "въ чукотскихъ сказкахъ, онъ / произноситъ условленную формулу" |
| ђы́нніку | ckt | proposed |  |  | in the formula by which a beaten man asks to be killed, "if I have become game to you" | "въ чукотскихъ сказкахъ, онъ / произноситъ условленную формулу" |
| ӈыркэ́ўркын | ckt | proposed |  | отправляться изъ страны оленныхъ чукочъ въ область Чукотскаго носа | "to set out from the country of the Reindeer Chukchi to the region of the Chukchi Cape" | "отправляться изъ страны оленныхъ чукочъ въ / область Чукотскаго носа" |
| ча̂јатыlа́ркын | ckt | proposed |  | уходить въ страхѣ |  | "«уходить въ страхѣ»"; commentary on a Chukchi text |
| ча̂ја | ckt | proposed |  |  | the first root of ча̂јатыlа́ркын "to go off in fear"; little used and of unclear origin | "малоупотребителенъ и его происхожденіе неясно" |
| тыlа | ckt | proposed |  |  | the second root of ча̂јатыlа́ркын "to go off in fear", from тыlэ́ркын "to go, to travel" | "малоупотребителенъ и его происхожденіе неясно. Второй" |
| тыlэ́ркын | ckt | proposed |  | идти, путешествовать |  | "Второй тыlа отъ тыlэ́ркын" |
| төр-е́ђынток | ckt | proposed |  | при первомъ выходѣ прохлаждающаго вѣтра |  | "«при первомъ выходѣ прохлаждающаго вѣтра»" |
| рыма́ђты | ckt | proposed |  | дальше даннаго пункта | "farther than a given point", the opposite of ва́єнӄач | "означаетъ дальше даннаго пункта въ противо- / положность"; commentary on Chukchi texts |
| ва́єнӄач | ckt | proposed | ва́єӈӄач |  |  | "которое означаетъ нахожденіе ближе даннаго пункта" |
| эlэ́тӓ | ckt | proposed |  |  | with најо̂́нат in the phrase translated "summer overtook them" | "Въ лѣтнее время чукчи совершенно не могутъ" |
| најо̂́нат | ckt | proposed |  |  | with эlэ́тӓ in the phrase translated "summer overtook them" | "Въ лѣтнее время чукчи совершенно не могутъ" |
| ро́чэ̀нкъ | ckt | proposed |  |  | in the phrase ро́чэ̀нкъ wу̀ті̀н-Экуlѵмэ́к, translated "across the river, on this side of the Kolyma" | "«за рѣкой по эту сторону Ко- / лымы»"; phrase of the Chukchi text |
| wу̀ті̀н-Экуlѵмэ́к | ckt | proposed |  |  | in the phrase ро́чэ̀нкъ wу̀ті̀н-Экуlѵмэ́к, translated "across the river, on this side of the Kolyma" | "«за рѣкой по эту сторону Ко- / лымы»" |
| ро́чһы-ра́мкын | ckt | proposed |  | зарѣчный народъ |  | "Чукчи съ западной тундры такъ называютъ людей" |
| нымтэ́ђын | ckt | proposed |  | предѣлъ жительствъ |  | "рубежъ чукотскихъ / поселеній" |
| эны́мкэ | ckt | proposed |  | не имѣющая жительствъ | "having no dwellings"; said of all the land beyond the limit of Chukchi settlement | "Вся страна, лежащая внѣ этого предѣла, считается" |
| та́н̀ӈы-нө́танөт | ckt | proposed |  | русской страной | "the Russian land": the Chukchi name for the country west of the Kolyma | "Страну къ западу отъ р. Колымы они / называютъ «русской страной»" |
| ныта́јєӈӄен | ckt | proposed |  | все грѣшное, недозволенное, ведущее за собой несчастіе |  | "«все грѣшное, недозволенное, / ведущее за собой несчастіе»"; commentary on Chukchi blood revenge |
| ынна́lек | ckt | proposed |  | пріятель, добрый знакомецъ |  | "«пріятель, добрый знакомецъ», человѣкъ, находящійся" |
| ӈэw-ту́мђын | ckt | proposed |  | товарищъ по женѣ |  | "буквально «товарищъ по женѣ». Чукчи вступаютъ" |
| ӈэw-ту́мђыт | ckt | proposed |  |  | the plural of ӈэw-ту́мђын "companion by wife", a partner in group marriage | "такія отношенія заключаются между близкими родственниками"; continuing "Чукчи вступаютъ между / собой въ отношенія перемѣннаго брака" |
| ӈэw-ту́мђу | ckt | proposed |  |  | in ӈэw-ту́мђу wа́ырђын, the union of "companions by wife" in group marriage | "очень укрѣпляетъ связь между людьми" |
| ныðэ́эркын | ckt | proposed |  | храпѣть |  | "говорится только примѣнительно къ / оленямъ" |
| хо́ркать | ru | proposed |  |  |  | "У русскихъ колымчанъ «хо́ркать»" |
| ђануwђоlа́wlен | ckt | proposed |  | обращенъ въ служители |  | "Въ чукотскомъ языкѣ есть нѣсколько словъ" |
| wы́јоlын | ckt | proposed |  | слуга, рабъ |  | "Въ чукотскомъ языкѣ есть нѣсколько словъ" |
| пу́рэl | ckt | proposed |  | рабъ иноплеменный, купленный или военноплѣнный |  | "Въ чукотскомъ языкѣ есть нѣсколько словъ для выраженія понятія / зависимости. Таковы" |
| ӓ̂му́lын | ckt | proposed |  | «безсильный человѣкъ» … «слуга, работникъ при чужомъ стадѣ и жилищѣ» | "a powerless man" properly; also "a servant, a worker at another's herd and dwelling" | "Въ чукотскомъ языкѣ есть нѣсколько словъ для выраженія понятія"; "собственно «без- / сильный человѣкъ»" |
| ђѵпі́lын | ckt | proposed |  | хлопочущій человѣкъ |  | "это слово одинаково прилагается къ членамъ семьи и къ работникамъ" |
| ӈа́учһын | ckt | proposed |  | рабыня, служанка, работница |  | "Для женщинъ существуетъ только слово" |
| ӄача́чһын-је́нен | ckt | proposed |  | попалъ въ брюхо, помимо органовъ жизни; не смертельно ранилъ | "hit in the belly, missing the vital organs; wounded not mortally" | "попалъ въ брюхо, помимо органовъ / жизни; не смертельно ранилъ" |
| ӄача́чһын | ckt | proposed |  | утроба, чрево | "womb, belly"; a rarely used form of ӄӓlэ́l-вын | "малоупотребительная форма отъ" |
| і́мім | ckt | proposed |  | неровно замерзшая земля, непокрытая снѣгомъ | "unevenly frozen ground not covered with snow" | "неровно замерзшая земля, непокрытая снѣгомъ" |
| рыкэтэмэ́ўркын | ckt | proposed |  | точно опредѣлять | "to determine exactly"; from кэтэ́м "just, exactly" | "точно опредѣлять» отъ" |
| кэтэ́м | ckt | proposed |  | какъ разъ |  | "отъ кэтэ́м «какъ разъ»" |
| ту́мђэпіl | ckt | proposed |  | дружокъ |  | "уменьши- / тельное и увеличительное слова одного и того же корня" |
| төмwа́јӈын | ckt | proposed |  | дѣтина | "a big fellow", an augmentative of тумђэ; used affectionately of the raven in a tale | "уменьши- / тельное и увеличительное слова одного и того же корня"; "увеличительная ласкательная" (1-363, Chukchi tale) |
| тумђэ | ckt | proposed |  |  | the root shared by the words for "little friend" and "big fellow", irregularly formed from ту́мђытум "comrade, companion" | "увеличительное слова одного и того же корня тумђэ" |
| ту́мђытум | ckt | proposed |  | товарищъ, спутникъ | "comrade, companion"; also enters as a component into many kinship terms | "товарищъ, спутникъ"; "входитъ также, какъ составная часть, въ очень многія опредѣленія" |
| ы̆ры́тті | ckt | proposed |  | лукъ съ приборомъ | "a bow with its gear"; the plural of ы̆ры́т "bow" | "Pl. отъ ы̆ры́т «лукъ»" |
| ы̆ры́т | ckt | proposed |  | «всякое стрѣляющее орудіе» … «лукъ» | "any shooting weapon"; "bow"; in the hunting tale it means a set-bow | "всякое стрѣляющее орудіе"; "употреблено въ смыслѣ самострѣлъ" |
| Ваа́lірђына | ckt | proposed |  |  | a man's name: the Chukchee a tale was taken down from in spring 1897; printed with the Russian case ending -а | "Записано отъ чукчи Ваа́lірђына" |
| Акона́йке | ckt | proposed | Акона́јке |  |  | "весною 1897 года на урочищѣ Акона́йке"; "Записано отъ чукчи" |
| Тӈэче́йвуӈэ | ckt | proposed |  |  | a personal name: Amonaigin's son in a tale | "также имя (его) знаю" |
| ӄу́н-нымӓ̀ | ckt | proposed |  | отдѣльнымъ поселеніемъ |  | "отдѣльнымъ поселеніемъ», т. е. не имѣющимъ со- / сѣднихъ стойбищъ" |
| мэјӈ-э́рмэчын | ckt | proposed |  | большой силачъ |  | "большой силачъ»"; "собственно «болѣе / сильный», Compar. отъ Adj." |
| нэ́рмэӄін | ckt | proposed |  |  | the adjective of which э́рмэчын, "stronger" (as a noun, "strong man"), is the comparative | "собственно «болѣе / сильный», Compar. отъ Adj." |
| ныӄӓ́łіӄін | ckt | proposed |  |  | a word of the phrase "lazy about tending the reindeer herd" | "лѣнивъ при оленьемъ стадѣ ходить"; "Чукотскія стада для своего охраненія" |
| ӄаа́јпу | ckt | proposed |  |  | a word of the phrase "lazy about tending the reindeer herd" | "лѣнивъ при оленьемъ стадѣ ходить"; "Чукотскія стада для своего охраненія" |
| lэ́јвук | ckt | proposed |  |  | a word of the phrase "lazy about tending the reindeer herd" | "лѣнивъ при оленьемъ стадѣ ходить"; "Чукотскія стада для своего охраненія" |
| ӄӓ́łе-нымтө́мђеты | ckt | proposed |  |  | the first part of the Chukchee proverb "to a lazy neighbour, an old reindeer" | "Чукотская пословица говоритъ" |
| мынрэ̂нђіlі́мык | ckt | proposed |  | поищемъ кормовища |  | "поищемъ кормовища». Лучшія моховища" |
| ітчуwђэӈэ́lђі̂ | ckt | proposed |  | тяжело вздохнула |  | "Первый корень ітч отъ при- / лагат." |
| ні́тчӓӄін | ckt | proposed |  | тяжелый |  | "Первый корень ітч отъ при- / лагат." |
| wыјэӈэl | ckt | proposed |  |  | the root the author expects as the second element of the verb "sighed heavily" | "второй долженъ былъ бы быть" |
| wыјэӈэ́lыркын | ckt | proposed |  |  | a verb that, the author says, does not exist on its own; from the second root of "sighed heavily" | "не существуетъ"; "второй долженъ былъ бы быть" (starred form of the Chukchi verb) |
| ныміlђэ́тӄін | ckt | proposed |  | добываетъ огонь |  | "Добываніе огня при помощи / чукотскаго деревяннаго огнива" |
| эӈэ̀ӈ-ӈэ́ўс̧ӄӓт | ckt | proposed |  | шаманская дѣвушка | "a shaman girl"; said of the girl killed in a tale | "шаманская дѣвушка, сама / себя закалывающая дѣвушка" |
| ӄӓтвэ̀н | ckt | proposed |  |  | with ӈэ́ўс̧ӄӓт, "woman, girl", it makes "a girl who stabs herself", after a shamanic trick | "шаманская дѣвушка, сама / себя закалывающая дѣвушка" |
| ӈэ́ўс̧ӄӓт | ckt | proposed |  | женщина |  | "собственно «женщина», но особеннаго слова / для дѣвушки не существуетъ" |
| ӄа́lђе-ӄе́ðа̂-ӈенӄа́ђчыӈын | ckt | proposed |  | мальчикъ, одѣтый въ цѣльно сшитое платье |  | "фокусъ встрѣчается также и у чукотскихъ шамановъ" |
| кы́нмэн | ckt | proposed |  | задняя стѣнка полога |  | "Одежда дѣтей до пяти-шести лѣтъ" |
| појаа́чен | ckt | proposed |  | задней стѣнкѣ шатра |  | "задняя стѣнка полога», примыкающая къ" |
| а̂́ттыlыт | ckt | proposed |  | собачники |  | "въ данномъ случаѣ торговые чукчи изъ / какого нибудь приморскаго поселка" |
| віlіwку́јһун | ckt | proposed |  | торговою крѣпостью | "trading fort"; the Chukchee name of the Anui fort, where the spring fair is held | "Чукчи называютъ эту крѣпость" |
| мајӈ-арма́ђты | ckt | proposed |  |  | a word of the phrase "they began to bow to the great chief" | "великому начальнику стали / кланяться"; "Чукчи называютъ эту крѣпость" (same Chukchi commentary) |
| lа́wты-таӄаӈӈо́а̂т | ckt | proposed |  |  | a word of the phrase "they began to bow to the great chief" | "великому начальнику стали / кланяться" |
| э́рэм | ckt | proposed |  | начальникъ, поставленный русскими |  | "начальникъ, поставленный русскими» слово того же корня" |
| э́рмэт | ckt | proposed |  | родовые старшины | "clan elders"; what the author supposes the former elders were called, from the root of э́рмэчын "strong man" | "прежніе родовые старшины назывались"; "у чукочъ въ настоящее время нѣтъ никакихъ" |
| іlђ-у́ккам | ckt | proposed |  | тарелка … бѣлая посудина | "plate", literally "white vessel"; a Chukchee coinage for a foreign object | "скаго языка при встрѣчѣ съ предметами и понятіями чужаго быта"; "буквально бѣлая посудина" |
| ко́јӈын | ckt | proposed |  |  |  | "ледяная чаша"; "создавать для / нихъ свои особенныя опредѣленія" |
| пі́lђыкук | ckt | proposed |  | чайникъ … котелъ съ горлышкомъ | "teapot", literally "kettle with a spout"; a Chukchee coinage | "котелъ съ горлышкомъ"; "создавать для / нихъ свои особенныя опредѣленія" |
| аӈа́нр̌ан | ckt | proposed |  | церковь … божій домъ | "church", literally "house of God"; a Chukchee coinage | "божій домъ"; "создавать для / нихъ свои особенныя опредѣленія" |
| та́јӈы-тора́ркын | ckt | proposed |  | исповѣдываться … освободиться отъ грѣховъ | "to go to confession", literally "to free oneself from sins" | "освободиться отъ грѣ- / ховъ"; "хотя чукочъ, бывающихъ у исповѣди" |
| тірк-э́рэм | ckt | proposed |  | солнечный владыка |  | "Такое названіе чукчи при- / даютъ государю" |
| тэӄ-э́рэм | ckt | proposed |  | исправникъ … начальникъ дани | "district police chief", literally "chief of the tribute" | "начальникъ дани"; "создавать для / нихъ свои особенныя опредѣленія" |
| ђе́ен-wет̀һа́wкурђын | ckt | proposed |  | лукавая рѣчь |  | "лукавая рѣчь"; "Чукчи вообще охотно прибѣгаютъ къ краснорѣчію" |
| ђе́ен | ckt | proposed |  |  | the first element of "cunning speech" (ђе́ен-wет̀һа́wкурђын), from the adjective ныђђі́нӄін "fierce, greedy, passionate; also sly" | "отъ / прилаг."; "Чукчи вообще охотно прибѣгаютъ къ краснорѣчію" |
| ныђђі́нӄін | ckt | proposed |  | «свирѣпый, алчный, страстный» … «хитрый, лукавый» | "fierce, greedy, passionate"; also "sly, cunning" | "свирѣпый, алчный, страстный»; также «хитрый, лукавый»" |
| ата́рђө | ckt | proposed |  | поднимать шумъ |  | "Чукчи вообще охотно прибѣгаютъ къ краснорѣчію" |
| нэ́lыркын | ckt | proposed |  |  | the verb in the phrase "to raise a noise" | "поднимать шумъ». Первый корень не- / яснаго происхожденія" |
| ӓ̂ӄӓ̀-ђі́wіӈіт | ckt | proposed |  | худой годъ |  | "у русскихъ колымчанъ «оспенный / годъ». Это названіе придаютъ" |
| нымтађнынӄа́ткен | ckt | proposed |  |  | a word the author explains only by reference to his note on нымтэ́ђын "limit of the settlements" | "см. № 4, прим. 26"; "появленіе оспы на тундрѣ къ западу отъ Колымы" |
| э́јһыс̧ӄӓ-рэ́мкын | ckt | proposed |  |  | here, the people of the camps on the Indigirka River | "жители стойбищъ у р. Индигирки" |
| нӓ̂ӄӓӈы́ттаӄін | ckt | proposed |  | худо убиваетъ |  | "У чукочъ для заразы нѣтъ точнаго опредѣленія" |
| а̂ӄа̀-ӈытты́ырђын | ckt | proposed |  | худое убиваніе |  | "У чукочъ для заразы нѣтъ точнаго опредѣленія" |
| мајӈ-а́рђырђын | ckt | proposed |  | великая болѣзнь |  | "У чукочъ для заразы нѣтъ точнаго опредѣленія" |
| ніwlэ́wкы | ckt | proposed |  | во время удлиненія (дней) |  | "Общее названіе времени / года отъ конца января" |
| тэӈ-урэ́тві-мэтэ́wкы | ckt | proposed |  | когда удлиненіе уже исполнилось |  | "Послѣдняя часть этого времени называется" |
| ђро̀-е̂́lђын | ckt | proposed |  | мѣсяцъ рожденія (телятъ) |  | "У чукочъ существуетъ / двоякое раздѣленіе года" |
| ынпlу́wlэӈ-јі̂́lһын | ckt | proposed |  | мѣсяцъ упрямаго стараго быка |  | "Во первыхъ по мѣсяцамъ, имена которыхъ" |
| чачанlо́рђын | ckt | proposed |  | (мѣсяцъ) зябнущаго вымени |  | "У чукочъ существуетъ / двоякое раздѣленіе года" |
| lееlо́рђын | ckt | proposed |  | (мѣсяцъ) обнаженія вымени | "(month of) the baring of the udder"; the third month of the Chukchee year, counted from the winter solstice | "У чукочъ существуетъ / двоякое раздѣленіе года"; "обнаженія вымени" |
| ђро̀-е̂́lһын | ckt | proposed |  | мѣсяцъ рожденія (телятъ) |  | "У чукочъ существуетъ / двоякое раздѣленіе года" |
| і́мlырыlын | ckt | proposed |  | мѣсяцъ водъ |  | "У чукочъ существуетъ / двоякое раздѣленіе года" |
| та́wтын-је̂́lђын | ckt | proposed |  | мѣсяцъ появленія листьевъ |  | "У чукочъ существуетъ / двоякое раздѣленіе года" |
| о̀м-је̂́lђын | ckt | proposed |  | теплый мѣсяцъ |  | "У чукочъ существуетъ / двоякое раздѣленіе года" |
| нэ̀ђ-і̂́lђын | ckt | proposed |  | мѣсяцъ обдиранія роговъ |  | "У чукочъ существуетъ / двоякое раздѣленіе года" |
| ӈэ́рђэђ-і̂́lђын | ckt | proposed |  | мѣсяцъ заморозковъ |  | "У чукочъ существуетъ / двоякое раздѣленіе года" |
| ђытһа̀-е̂́lђын | ckt | proposed |  | осенній мѣсяцъ |  | "У чукочъ существуетъ / двоякое раздѣленіе года" |
| јара́учын | ckt | proposed |  | (мѣсяцъ) узкаго мяса |  | "У чукочъ существуетъ / двоякое раздѣленіе года" |
| ӄу́уlэђ-і̂́lһын | ckt | proposed |  | мѣсяцъ съуженія дней |  | "Началомъ этого счета" |
| ӄу́уlэђ-у́тір | ckt | proposed |  |  | the interval between the twelfth and first months, fixed on the three shortest days of winter, where the count of months begins | "который чукчи / опредѣляютъ довольно точно" |
| тур-ӓ̂lэ́тык | ckt | proposed |  | во время перваго снѣга |  | "начинается вообще съ перваго снѣга" |
| ђытһа́к | ckt | proposed |  | осенью |  | "начинается вообще съ перваго снѣга" |
| ӄууlэ́тык | ckt | proposed |  | во время съуженія дней |  | "начинается вообще съ перваго снѣга" |
| ђро́к | ckt | proposed |  | весною |  | "начинается вообще съ перваго снѣга" |
| ђро̀-пчы́ткөк | ckt | proposed |  | при окончаніи рожденія |  | "начинается вообще съ перваго снѣга" |
| кы́ткытык | ckt | proposed |  | во время перваго лѣта |  | "начинается вообще съ перваго снѣга" |
| төр | ckt | proposed |  |  |  | "начинается вообще съ перваго снѣга"; "во время перваго появленія прохлады" |
| е́ђынток | ckt | proposed |  | во время перваго появленія прохлады |  | "начинается вообще съ перваго снѣга" |
| ӈэ́рђэрык | ckt | proposed |  | во время замо- розковъ |  | "начинается вообще съ перваго снѣга" |
| lӓlє́н̀къ | ckt | proposed |  | зимой |  | "объединяются подъ именемъ" |
| э́lэк | ckt | proposed |  | лѣтомъ |  | "а №№ 7 и 8 подъ именемъ" |
| јаwры́ӈађ | ckt | proposed |  | съ будущаго года |  | "Начало года называется" |
| ӓ̂ӄӓ́ткуркын | ckt | proposed |  | умирать отъ заразы |  | "умирать отъ заразы» собственно «худо пребывать»" |
| ӓ̂ӄӓ-а̂ӄа | ckt | proposed |  | худой |  | "одинъ изъ неопредѣленныхъ терминовъ" |
| ам-ја́ра-wу́рра | ckt | proposed |  | на разстояніи возможности видѣть … жилище | "at the distance at which a dwelling can be seen"; a rough measure, five to ten versts | "на разстояніи возможности видѣть"; "У чукочъ не существуетъ никакой мѣры пространства" |
| ам-ја́ра-wурра́ | ckt | proposed | ам-ја́ра-wу́рра |  |  | "удареніе въ / концѣ для большей выразительности"; "въ текстѣ" |
| lы́нјот | ckt | proposed |  |  | a word of the phrase rendered "doomed to be killed" | "со всѣми «обреченными убіенію»" |
| рыно́урђын | ckt | proposed |  | дымовое отверстіе шатра |  | "дымовое отверстіе шатра" |
| ђѵмы́ђ | ckt | proposed |  |  |  | "здѣсь Adj. Poss."; "переведено словомъ «родимый»" |
| ту́мђін | ckt | proposed |  | родимый | "my own, dear one"; the possessive adjective of ту́мђытум "comrade", so translated in this tale | "Здѣсь Adj. Poss. ту́мђін переведено словомъ «родимый»" |
| ӈі́нӄӓін | ckt | proposed |  |  |  | "ђѵмы́ђ ту́мђін ӈі́нӄӓін" |
| ту́мђыт | ckt | proposed |  | домочадцы, семья | "members of the household, family"; the plural of ту́мђытум | "Plur. ту́мђыт употребляется въ смыслѣ «домочадцы, семья»" |
| Ђѵмні́н | ckt | proposed |  |  | opens phrases translated "my life", "my family", "my uncle came" | "напр. Ђѵмні́н / ту́мђыт «моя семья»" |
| ну́тэ | ckt | proposed |  |  | a word of the phrase "carried out to the field", the usual expression for burial | "ну́тэ мытынlэ́ӓ̂н «унесли на поле». Обычное выраженіе для / погребенія" |
| мытынlэ́ӓ̂н | ckt | proposed |  |  | a word of the phrase "carried out to the field", the usual expression for burial | "«унесли на поле». Обычное выраженіе для / погребенія" |
| пеlа́рат | ckt | proposed |  | покинутыѳ дома | "abandoned houses"; tents left without an owner | "пеlа́рат «покинутыѳ дома». Число такихъ шатровъ" |
| тэ́нміlђыт | ckt | proposed |  | ремни, которыми оболочка шатра привязывается къ его деревянной основѣ | "the thongs by which the tent cover is tied to its wooden frame" | "«ремни, которыми оболочка шатра привязывается / къ его деревянной основѣ»" |
| нуwічһытэ́тӄін | ckt | proposed |  |  | the first, stronger verb of two from one root in the phrase "everything rotted and decayed away" | "«сгнило и ис- / тлѣло все»; плеоназмъ, такъ какъ оба слова одного корня" |
| нуwі́lэтӄін | ckt | proposed |  |  | one of two verbs of one root in a phrase glossed "it all rotted and decayed" (a pleonasm); the other, the first of the two, is the stronger in meaning | "плеоназмъ, такъ какъ оба слова одного корня" |
| рӓ̂нут | ckt | proposed | рӓ̂́нут |  |  | "нуwі́lэтӄін рӓ̂нут «сгнило и ис- / тлѣло все»" |
| тэ́wрыт | ckt | proposed |  | три основные столба, связанные вверху между собою и служащіе основою шатра | "the three main poles, tied together at the top and serving as the frame of the tent" | "тэ́wрыт «три основные столба, связанные вверху между / собою" |
| тэ́wрыріl | ckt | proposed |  | приборъ столбовъ |  | "Взятые вмѣстѣ они называются тэ́wрыріl" |
| а̂́мріl | ckt | proposed |  | скелетъ |  | "Сравн. а̂́мріl «скелетъ»" |
| о́рђуреl | ckt | proposed |  | собраніе саней |  | "о́рђуреl «собраніе саней»" |
| а̂ттыlэ́тјі̂ | ckt | proposed |  | уѣхала на собакахъ |  | "а̂ттыlэ́тјі̂ «уѣхала на собакахъ». Оленные чукчи" |
| Єlы́ђыкына | ckt | proposed |  |  | a form of the man's name Elygyky; the tale line has 'to my cousin Elygyky, the asker for death', whose death is told in tale 8 | "Єlы́ђыкына вірітыlэ́къ, см. ниже текстъ № 8" |
| вірітыlэ́къ | ckt | proposed |  |  | in the tale line translated 'to my cousin Elygyky, the asker for death' | "Єlы́ђыкына вірітыlэ́къ, см. ниже текстъ № 8" |
| вачһа́аркын | ckt | proposed |  |  | a contemptuous form of the verb ва́ркын 'to be', used of a woman who had abandoned the herd | "вачһа́аркын уничижительная форма отъ глагола ва́ркын" |
| ва́ркын | ckt | proposed |  | быть |  | "уничижительная форма отъ глагола ва́ркын / «быть»" |
| а̂ӄа̀-вэ̂-ва́lын | ckt | proposed |  | не поддающійся смерти | "not yielding to death"; said of a shaman | "а̂ӄа̀-вэ̂-ва́lын, эӈэ́ӈыlын «не поддающійся смерти, шаманъ»" |
| чо́урђын | ckt | proposed |  | передняя стѣна полога, приподнимаемая для входа |  | "чо́урђын «передняя стѣна полога, приподнимаемая для входа»" |
| ва́та | ckt | proposed |  |  | in ва́та і́тыlын, literally "living, staying": those kept wholly by another household, chiefly adopted sons-in-law | "ва́та і́тыlын буквально «проживая пребывающій»" |
| і́тыlын | ckt | proposed |  |  | in ва́та і́тыlын, literally "living, staying": those kept wholly by another household, chiefly adopted sons-in-law | "ва́та і́тыlын буквально «проживая пребывающій»" |
| lі́ђlіӄӄӓђті | ckt | proposed |  | яички |  | "lі́ђlіӄӄӓђті / «яички»; я предпочелъ перевести болѣе въ духѣ русскаго языка «сѣмена»" |
| ва́ырђын | ckt | proposed | Ва́ырђын |  |  | "Ђѵмні́н ва́ырђын" |
| о́ставку | ru | proposed |  | маленькій погребокъ |  | "сдѣлалъ о́ставку, маленькій погребокъ" |
| ђэӈэ́ўнд̀уlін | ckt | proposed |  | стерегъ за жену |  | "ђэӈэ́ўнд̀уlін буквально: «стерегъ за жену». По чукотскимъ брач- / нымъ обычаямъ" |
| эӈінӄӓ́јкє̆lін | ckt | proposed |  | бездѣтная | "childless" (of a woman) | "«бездѣтная, покинулъ». Чукотскіе браки / вообще не отличаются прочностью" |
| пеlа́нен | ckt | proposed |  | покинулъ | "(he) left (her)"; said of a marriage | "эӈінӄӓ́јкє̆lін, пеlа́нен «бездѣтная, покинулъ». Чукотскіе браки" |
| пэ́нін-ӈэ́wӓн | ckt | proposed |  | старшая жена |  | "пэ́нін-ӈэ́wӓн «старшая жена» обыкновенно имѣетъ преимущество" |
| тур-ӈэ́wӓн | ckt | proposed |  | младшая жена |  | "взятой послѣ, тур-ӈэ́wӓн «младшая жена»" |
| Пантеlе́јӄан | ckt | proposed |  | деревня Пантелеиха | "the village of Panteleikha"; by the hill of the same name, 40 versts from Nizhne-Kolymsk | "Пантеlе́јӄан — деревня Пантелеиха около сопки того-же имени" |
| ъмыlо́ | ckt | proposed |  |  | the word answering to 'all' in phrases such as 'all died out' and 'my whole life' | "ъмыlо́ ӈочє́ты ђа́нмыткөlаат ӄа́ат" |
| ӈочє́ты | ckt | proposed |  |  |  | "ъмыlо́ ӈочє́ты ђа́нмыткөlаат ӄа́ат. Отношенія между чук- / чами и русскими" |
| ђа́нмыткөlаат | ckt | proposed |  |  |  | "ђа́нмыткөlаат ӄа́ат. Отношенія между чук- / чами и русскими" |
| ӄа́ат | ckt | proposed |  |  | 'reindeer' (plural), as in a phrase glossed 'bright red copper reindeer' | "ђа́нмыткөlаат ӄа́ат. Отношенія между чук- / чами и русскими" |
| јанр̌а̂́-lа̀ўl | ckt | proposed |  | особый человѣкъ |  | "јанр̌а̂́-lа̀ўl буквально: «особый человѣкъ»" |
| ја́нр̌а-ӈа̀w | ckt | proposed |  | женщина, не имѣющая мужа, дѣвушка, разводка, или же вдова | "a woman without a husband: a girl, a divorced woman, or a widow" | "ја́нр̌а-ӈа̀w — женщина, не имѣю- / щая мужа" |
| ја̂́рат | ckt | proposed |  |  |  | "ја̂́рат ѵм е́ўр јајва́чірђын" |
| е́ўр | ckt | proposed |  |  |  | "ја̂́рат ѵм е́ўр јајва́чірђын" |
| јајва́чірђын | ckt | proposed |  |  |  | "е́ўр јајва́чірђын єнӄа́н" |
| єнӄа́н | ckt | proposed |  |  |  | "јајва́чірђын єнӄа́н нананаӄа́ђчыӈын" |
| нананаӄа́ђчыӈын | ckt | proposed |  |  |  | "єнӄа́н нананаӄа́ђчыӈын. Дѣй- / ствительно судьба маленькихъ дѣтей" |
| чітэ́ўн | ckt | proposed |  |  |  | "чітэ́ўн акка́ђты тытэђђэ́ӈыркын. Разсказчикъ" |
| акка́ђты | ckt | proposed |  |  |  | "чітэ́ўн акка́ђты тытэђђэ́ӈыркын" |
| тытэђђэ́ӈыркын | ckt | proposed |  |  |  | "акка́ђты тытэђђэ́ӈыркын. Разсказчикъ" |
| і́рӓlӄӓl | ckt | proposed |  | матеріалъ на одежду | "material for clothing"; here for winter clothing, made new every winter | "і́рӓlӄӓl — матеріалъ на одежду, конечно зимнюю. При чукот- / скомъ образѣ жизни" |
| ђа́lђа-lе́ђlеӄӄај | ckt | proposed |  | птичьи яички |  | "ђа́lђа-lе́ђlеӄӄај «птичьи яички». Русскіе и чукчи въ маѣ" |
| нутэ́рђын | ckt | proposed |  | погребъ |  | "нутэ́рђын «погребъ». Чукчи вырубаютъ топоромъ яму" |
| ма́ђны | ckt | proposed |  | оставка |  | "ма́ђны «оставка», всякая кладь, оставленная" |
| ђѵмні́н | ckt | proposed |  |  | 'my', as in phrases glossed 'my wintering place' and 'my family' | "ђѵмні́н lӓ̂lэӈі́ткін «мое мѣсто зимовья»" |
| lӓ̂lэӈі́ткін | ckt | proposed |  |  | in ђѵмні́н lӓ̂lэӈі́ткін, glossed "my wintering place" | "ђѵмні́н lӓ̂lэӈі́ткін «мое мѣсто зимовья»" |
| ыlвэ̀-ну́тэнут | ckt | proposed |  | мѣстность, богатая дикими оленями |  | "ыlвэ̀-ну́тэнут — / «мѣстность, богатая дикими оленями»" |
| ӓ̂lэ́тык | ckt | proposed |  |  |  | "затѣмъ слѣдуетъ тур / -ӓ̂lэ́тык у русскихъ колымчанъ «по первой порохѣ»"; second half of a season name in the Chukchi series |
| ђытһа́н | ckt | proposed |  | осень |  | "Чукчи утверждаютъ, что течка дикихъ оленей" |
| Вере́тірђын | ckt | proposed | вере́тірђын |  |  | "Вере́тірђын. / Добровольная смерть."; title of a Chukchi text |
| вере́тірђын | ckt | proposed |  | добровольная смерть |  | "«добровольная смерть». У чукочъ каждый человѣкъ" |
| Омыlо́ђ | ckt | proposed |  | Омолонъ | "the Omolon"; the largest tributary of the Kolyma | "Омыlо́ђ ђі̂́ðін «Омолонъ перешелъ»" |
| ђі̂́ðін | ckt | proposed |  | перешелъ | "crossed"; said of people crossing the Omolon River | "Омыlо́ђ ђі̂́ðін «Омолонъ перешелъ»" |
| Тре́н̀н̀он | ckt | proposed |  | Среднеколымскъ | "Sredne-Kolymsk"; the Chukchee name of the town | "въ г. Среднеколымскъ, по чукотски / Тре́н̀н̀он" |
| ӄа́с̧му-wа́ырђын | ckt | proposed |  | несчастье |  | "ӄа́с̧му-wа́ырђын «несчастье», въ отличіе отъ та́јӈу-wа́ырђын" |
| та́јӈу-wа́ырђын | ckt | proposed |  |  | contrasted with ӄа́с̧му-wа́ырђын 'misfortune', which is evil from outside causes with no wrongdoing of one's own in it | "въ отличіе отъ та́јӈу-wа́ырђын, / выражаетъ зло" |
| Унку́уl | evn | proposed |  |  |  | "Унку́уl — тундренный тунгусъ Прокопій Атласовъ"; name of a man the book calls a Tungus |
| етынва́та | ckt | proposed |  | при чужомъ хозяйствѣ | "with another's household"; travelling light with someone else's tent, contrary to Chukchee custom | "етынва́та трен̀н̀онта́е̂ «при чужомъ хозяйствѣ" |
| трен̀н̀онта́е̂ | ckt | proposed |  | въ Среднеколымскъ отправился | "set off to Sredne-Kolymsk" | "«при чужомъ хозяйствѣ въ Средне- / колымскъ отправился», т. е. противно чукотскому обыкновенію" |
| нануwђе́чыку | ckt | proposed |  |  | in нануwђе́чыку ві̂̀-нlы́ткук нэнчічэ́тјӓ̂н, glossed "they examined in the rectum after death": the cutting open of a corpse to find the cause of illness | "нануwђе́чыку ві̂̀-нlы́ткук нэнчічэ́тјӓ̂н «въ прямой кишкѣ / послѣ смерти разсматривали»" |
| ві̂̀-нlы́ткук | ckt | proposed |  |  | in нануwђе́чыку ві̂̀-нlы́ткук нэнчічэ́тјӓ̂н, glossed "they examined in the rectum after death": the cutting open of a corpse to find the cause of illness | "нануwђе́чыку ві̂̀-нlы́ткук нэнчічэ́тјӓ̂н «въ прямой кишкѣ" |
| нэнчічэ́тјӓ̂н | ckt | proposed |  |  | in нануwђе́чыку ві̂̀-нlы́ткук нэнчічэ́тјӓ̂н, glossed "they examined in the rectum after death": the cutting open of a corpse to find the cause of illness | "ві̂̀-нlы́ткук нэнчічэ́тјӓ̂н «въ прямой кишкѣ / послѣ смерти разсматривали»" |
| рырыlны́рыркын | ckt | proposed |  | провожать |  | "рырыlны́рыркын — «провожать». Говорится также о людяхъ" |
| вірі́тыlын | ckt | proposed |  |  | one who is being put to death at his own request (voluntary death) | "принимающихъ непосредственное участіе въ умерщвленіи такого вірі́тыlын" |
| тыђі́нр̌ыркын | ckt | proposed |  | выдергивать что нибудь застрявшее |  | "тыђі́нр̌ыркын «выдергивать что нибудь застрявшее». Чукчи" |
| нота́-н-рѐlык | ckt | proposed |  | унеся на поле |  | "нота́-н-рѐlык «унеся на поле». Трупы или сожигаютъ" |
| па́ра-а́ттек | ckt | proposed |  | нарта съ грядкой |  | "па́ра-а́ттек «нарта съ грядкой»" |
| А̂ра̀-вере́тірђын | ckt | proposed |  | Ложная добровольная смерть | "False voluntary death"; the title of a Chukchi tale | "А̂ра̀-вере́тірђын. / Ложная добровольная смерть."; title of a Chukchi text |
| єнӄана́та | ckt | proposed |  |  | in єнӄана́та ӄе́мwа вере́тыӈое̂, glossed "at this, out of anger, he asked for death" | "єнӄана́та ӄе́мwа вере́тыӈое̂ «на это изъ гнѣва запросилъ" |
| ӄе́мwа | ckt | proposed |  |  | in єнӄана́та ӄе́мwа вере́тыӈое̂, glossed "at this, out of anger, he asked for death" | "єнӄана́та ӄе́мwа вере́тыӈое̂ «на это изъ гнѣва" |
| вере́тыӈое̂ | ckt | proposed |  |  | in єнӄана́та ӄе́мwа вере́тыӈое̂, glossed "at this, out of anger, he asked for death" | "«на это изъ гнѣва запросилъ / смерти»" |
| эм-му́уlыт | ckt | proposed |  | имѣющіе только упряжныхъ оленей |  | "эм-му́уlыт «имѣющіе только упряжныхъ оленей»" |
| ја́нр̌а-ӄа́ат | ckt | proposed |  | особые олени |  | "ја́нр̌а-ӄа́ат / «особые олени», т. е. олени, не дрессированные" |
| рӓ̂́нут | ckt | proposed |  | что |  | "рӓ̂́нут Pron. «что»; въ смыслѣ Sb." |
| мы̆lэ́lыт | ckt | proposed |  | изломанныя | "broken"; of the pieces of a travelling sledge | "мы̆lэ́lыт јы́lђыlыт «изломанныя и притачанныя». Чукотская" |
| јы́lђыlыт | ckt | proposed |  | притачанныя | "lashed on, spliced"; of the pieces of a travelling sledge | "мы̆lэ́lыт јы́lђыlыт «изломанныя и притачанныя». Чукотская" |
| а̂́тты-ра́мкычһын | ckt | proposed |  | собачій народъ | "the dog people"; dogs inhabiting a region on the road to the world of the dead | "а̂́тты-ра́мкычһын ва́јєнӄат ва́ркын «собачій народъ поближе" |
| ва́јєнӄат | ckt | proposed |  | поближе | "nearer" | "а̂́тты-ра́мкычһын ва́јєнӄат ва́ркын «собачій народъ поближе" |
| тэӈ-кӓчы́кун | ckt | proposed |  | соотвѣтственно твоему знанію, соотвѣтственно твоей волѣ | "according to your knowledge, according to your will" | "тэӈ-кӓчы́кун ым «соотвѣтственно твоему знанію" |
| ры́нђы-ӄора́ӈы | ckt | proposed |  | пугливый олень |  | "ры́нђы-ӄора́ӈы «пугливый олень». Олень вдали отъ стада" |
| нуwапа́ӄөӄен | ckt | proposed |  | ѣдятъ мухоморъ | "(they) eat fly-agaric"; of people who use it as an intoxicant | "«ѣдятъ мухоморъ люди». Собственно / мухоморъ wа́паӄ употребляется" |
| wа́паӄ | ckt | proposed |  | мухоморъ | "fly agaric", the mushroom, used as an intoxicant | "мухоморъ wа́паӄ употребляется, какъ опьяняющее средство, коряками, а у чукочъ / встрѣчается рѣдко"; the Chukchi note's own word; the Koryak are named as users of the fungus, not of the word |
| Ја́ај-ва́ам | ckt | proposed |  | рѣка Анадыръ |  | "Ја́ај-ва́ам «рѣка Анадыръ»" |
| ја́ађlа̂н | ckt | proposed |  | анадырщикъ |  | "ја́ађlа̂н «анадырщикъ». Главное / русское поселеніе" |
| һу́јһуӄӓј | ckt | proposed |  | крѣпостца |  | "русское поселеніе на Анадырѣ Марково называется һу́јһуӄӓј «крѣпостца»" |
| о́рђоор | ckt | proposed |  |  | a word of the phrase "the sledges thus spent the night behind the dwelling, as if belonging to the dead man" | "о́рђоор вај єн̀ӈі́н̀ ја́рађ јааlе́ђты кі́wкі̂" |
| вај | ckt | proposed |  |  | a word of the phrase "the sledges thus spent the night behind the dwelling, as if belonging to the dead man" | "о́рђоор вај єн̀ӈі́н̀" |
| єн̀ӈі́н̀ | ckt | proposed |  |  | a word of the phrase "the sledges thus spent the night behind the dwelling, as if belonging to the dead man" | "вај єн̀ӈі́н̀ ја́рађ" |
| ја́рађ | ckt | proposed |  |  | a word of the phrase "the sledges thus spent the night behind the dwelling, as if belonging to the dead man" | "єн̀ӈі́н̀ ја́рађ јааlе́ђты" |
| јааlе́ђты | ckt | proposed |  |  | a word of the phrase "the sledges thus spent the night behind the dwelling, as if belonging to the dead man" | "ја́рађ јааlе́ђты кі́wкі̂" |
| кі́wкі̂ | ckt | proposed |  |  | a word of the phrase "the sledges thus spent the night behind the dwelling, as if belonging to the dead man" | "јааlе́ђты кі́wкі̂, ӄӓну́р ві̂́lін «санки" |
| ӄӓну́р | ckt | proposed |  |  | a word in phrases the author translates with "as if": "as if belonging to the dead man", "as if their straps" | "кі́wкі̂, ӄӓну́р ві̂́lін «санки / же такъ сзади жилища ночевали" |
| ві̂́lін | ckt | proposed |  |  | a word of the phrase "the sledges thus spent the night behind the dwelling, as if belonging to the dead man" | "ӄӓну́р ві̂́lін «санки / же такъ сзади жилища ночевали, какъ бы принадлежащія мертвецу»" |
| рінэнрэlэ́ўткуі̂ | ckt | proposed |  |  | a word of the phrase "they will mix me together with you on the reindeer, on what is outside, on anything", said of spirits avenging a broken death vow | opens a phrase of the Chukchi text: "рэ́ӄӓк «смѣшаютъ / меня вмѣстѣ съ тобой на оленяхъ" |
| ӄа́ак | ckt | proposed |  |  | a word of the phrase "they will mix me together with you on the reindeer, on what is outside, on anything", said of spirits avenging a broken death vow | in the phrase quoted from the Chukchi tale: "«смѣшаютъ / меня вмѣстѣ съ тобой на оленяхъ, на наружно пребывающемъ" |
| ӈарђынкенаӄа́јык | ckt | proposed |  |  | a word of the phrase "they will mix me together with you on the reindeer, on what is outside, on anything", said of spirits avenging a broken death vow; the diminutive of an adjective "being outside" | the next note derives it from a Chukchi adjective: "Dimin. отъ Adj. ӈа́рђынкен «наружно пребывающій»" |
| рэ́ӄӓк | ckt | proposed |  |  | a word of the phrase "they will mix me together with you on the reindeer, on what is outside, on anything", said of spirits avenging a broken death vow | closes the quoted phrase, "на чемъ нибудь». / Смѣшаютъ конечно духи, мстящіе за нарушеніе смертнаго обѣта" |
| ӈа́рђынкенаӄај | ckt | proposed |  |  | a diminutive of ӈа́рђынкен "being outside", of the outer world as against the dwelling; used here as a noun, for the field pursuits away from house and herd | "Dimin. отъ Adj. ӈа́рђынкен «наружно пребывающій», принадлежащій внѣшнему міру" |
| ӈа́рђынкен | ckt | proposed |  | наружно пребывающій |  | "принадлежащій внѣшнему міру / въ противоположеніи жилищу человѣка" |
| Ара́ро | ckt | proposed |  |  | a man's name: a rich reindeer owner on the Indigirka, long head of the tundra Chukchee, respected for wealth, age and wisdom | a headman of the Chukchi: "долгое / время бывшій головою тундренныхъ чукочъ" |
| э́ј̌ӈы | ckt | proposed |  | Волкъ | "wolf" | phrase about the reindeer Chukchi: "къ / волку и къ злому духу совершенно одинаково относятся оленные" |
| є́ррі | ckt | proposed |  | и | "and", as in the tale title "The Fox and the Dog" | a conjunction in Chukchi phrases and tale titles: "Записано отъ чукчи Айвана на урочищѣ Акона́јке" |
| кэ́lэ | ckt | proposed | Кэ́lє |  |  | "къ / волку и къ злому духу совершенно одинаково относятся оленные" |
| таӈ-кы́нмаl | ckt | proposed |  |  | a word of the sentence "the reindeer people regard the wolf and the evil spirit quite alike" | in the sentence glossed "волку и къ злому духу совершенно одинаково относятся" |
| нынте́нмыӄен | ckt | proposed |  |  | a word of the sentence "the reindeer people regard the wolf and the evil spirit quite alike" | in the sentence glossed "совершенно одинаково относятся оленные" |
| чаwчуwа́та | ckt | ratified |  | оленные | "the reindeer people", who in this sentence regard the wolf and the evil spirit quite alike | the subject, "злому духу совершенно одинаково относятся оленные"; aligned with The Chukchee (the inflected Ча́wчуwат, as The Chukchee rules Čawčuwaˊt); ckt, the editor's ruling 2026-12-25 |
| чіпчі́ӈыlэт | ckt | proposed |  | жадная суета |  | a season of the herders: "«жадная суета», приблизительно во второй поло- / винѣ апрѣля" |
| Тынпу́урђын | ckt | proposed |  |  | a man's name: a Chukchee from whom tales were taken down in autumn 1897 | the teller: "Записано отъ чукчи Тынпу́урђын’а осенью 1897 года" |
| а̂ттоора́lын | ckt | proposed |  | хозяинъ стойбища |  | "«хозяинъ стойбища», собственно, человѣкъ, по- / ставившій свой шатеръ впереди" |
| чаwчуwа̀-ђа́јмычы̂-lа́ўlчыӈын | ckt | proposed |  | богатый оленями, разбогатѣвшій человѣкъ | "a man rich in reindeer, who has grown rich" | commentary on a Chukchi text: "«богатый оленями, разбога- / тѣвшій человѣкъ»" |
| ча́wчу | ckt | proposed |  | богатый оленями |  | "также служитъ племеннымъ именемъ / оленныхъ чукочъ въ противоположность приморскимъ" |
| ђа́јмычыlын | ckt | proposed |  | человѣкъ, богатый тѣмъ богатствомъ, которое пріобрѣтается торговлей | "a man rich in the kind of wealth got by trade": furs, tea, tobacco and other goods, or money | "богатый тѣмъ богатствомъ, которое пріобрѣтается торговлей" |
| кы́т-ӄамы́твае̂ | ckt | proposed |  | сильно наѣлся, нажрался |  | "«сильно наѣлся, нажрался». У чукочъ главное / значеніе имѣетъ вечерняя трапеза" |
| кона́ђте | ckt | proposed |  |  | a word of the phrase "they took off the trousers, all the clothing", of a corpse being stripped | from the Chukchi text of note 4: "«штаны сняли, все платье». / Трупъ умершаго человѣка немедленно раздѣваютъ" |
| нэ́ђтынэт | ckt | proposed |  |  | a word of the phrase "they took off the trousers, all the clothing", of a corpse being stripped | in the phrase glossed "«штаны сняли, все платье»" |
| і́рыт | ckt | proposed |  |  | a word of the phrase "they took off the trousers, all the clothing", of a corpse being stripped | closes the phrase glossed "«штаны сняли, все платье»" |
| ӄӓнпэ́тынэт | ckt | proposed |  | разбери ихъ, т. е. туши |  | "«разбери ихъ, т. е. туши»" |
| рыпэ́эркын | ckt | proposed |  | разбивать, разбирать тушу мяса на части | "to break up, to butcher a carcass into pieces" | explained beside the Chukchi word of the text: "бивать, разбирать тушу мяса на части" |
| ӄоремте́lын | ckt | proposed |  | оленій всадникъ |  | "Это имя чукчи даютъ ламутамъ, которые дѣйствительно являются" |
| ӄор-емте́lын | ckt | proposed | ӄоремте́lын |  |  | the source of the Chukchi name: "«несомый на / оленьей (спинѣ)». Это имя чукчи даютъ ламутамъ" |
| ӄаара́мкын | ckt | proposed |  | оленній народъ … ламутъ | "reindeer people" (literally), "Lamut"; the Chukchee general name for all the Tungus | "у чукочъ есть также общее названіе для всего тунгус- / скаго народа" |
| ӄоремтѐ-ӄаара́мкыт | ckt | proposed |  | верхооленные тунгусы |  | continues the Chukchi names for Tungus: "Полное имя ламутовъ есть ӄоремтѐ-ӄаара́мкыт «верхооленные тунгусы»" |
| о́рђу-ӄаара́мкыт | ckt | proposed |  | санныхъ тунгусовъ | "sledge Tungus": those of the western tundra, whom the author takes to be really Tungusized Yukaghir | "чукчи отличаютъ «санныхъ тунгусовъ»" |
| ђамӈыlо́ӈӈоlен | ckt | proposed |  | стали дѣлать гаданіе |  | a word of the Chukchi text: "«стали дѣлать гаданіе». Погребальное гаданіе" |
| а̂lа́нвена | ckt | proposed |  | орудіе для соскабливанія кала … хальбай | "a tool for scraping off dung" (literally), khalbai in Kolyma Russian; a large stone scraper the Chukchee women use on thick skins | a tool the Chukchi women use: "Такъ называется большой каменный скребокъ, при / помощи котораго чукчанки соскабливаютъ" |
| ена́нвена | ckt | proposed |  | Орудіе для скобленія шкуръ … аутъ | "a tool for scraping skins", aut in local Russian; an iron scraper | "по чукотски / ена́нвена" |
| wу́кы-по́јђын | ckt | proposed |  | рукоятка для камня … камень де́рьво | "handle for a stone" (literally), "stone wood" in Kolyma Russian; the two-handed wooden haft of the iron skin scraper | the frame of the Chukchi scraper: "двоеручная оправа этого скребка называется wу́кы-по́јђын" |
| де́рьво | ru | proposed |  |  |  | the Russian name on the Kolyma: "у русскихъ на Колымѣ «камень де́рьво»" |
| ні́ўӄін | ckt | proposed |  | говоритъ | "says" | word of the Chukchi text: "«говоритъ: ‚пусть пѣшкомъ!‘»" |
| ма́чынан | ckt | proposed |  |  | a word of "let it be on foot!": the dead man, questioned in the funeral divination, declines to be taken by reindeer | in the phrase glossed "«говоритъ: ‚пусть пѣшкомъ!‘»" |
| чэ́јвӓ | ckt | proposed |  |  | a word of "let it be on foot!": the dead man, questioned in the funeral divination, declines to be taken by reindeer | closes the phrase glossed "«говоритъ: ‚пусть пѣшкомъ!‘»" |
| кэӈу́нэ | ckt | proposed |  | короткій деревянный посохъ | "a short wooden staff", usually with a reindeer-antler knob, leaned on in running to lengthen the stride | "чукчи между прочимъ опираются на него во время" |
| опо́пө | ckt | proposed |  |  | a word opening two phrases: "let you leave your tent" and the threat "now we will shoot you!" | opens a phrase of the Chukchi text: "«вотъ мы тебя выстрѣлимъ!»" |
| ӄапеlа́ђын | ckt | proposed |  |  | a word of the phrase "let you leave your tent" | "«пусть твой шатеръ ты / покинешь», Чукотскій шатеръ при постоянныхъ кочевкахъ" |
| ђыні́н | ckt | proposed |  |  | a word in several phrases the author translates with "you" or "your", as "in what state is your peace?", a greeting about the herd | in Chukchi phrases, such as the one glossed "«тебѣ много назначенныхъ въ жены»" |
| ӄа́аран | ckt | proposed |  | небольшая, со всѣхъ сторонъ закрытая кибитка для перевозки дѣтей, больныхъ женщинъ и т. д. во время кочевокъ | "a small covered wagon, closed on all sides, for carrying children, sick women, etc. on migrations" | an item of the Chukchi household: "небольшая, со всѣхъ сторонъ закрытая кибитка для / перевозки дѣтей" |
| у́ттӓмыт | ckt | proposed |  | жерди |  | "у́ттӓмыт — жерди, / изъ которыхъ составляется переплетъ шатра" |
| ва́рет | ckt | proposed |  | палки, связанныя по двѣ и поставленныя стоймя | "sticks tied in pairs and set upright", which bear the crosspieces of the tent | "ва́рет — палки, связанныя по двѣ" |
| ратјыђо́lђын | ckt | proposed |  | нарта, на которой перевозятъ наружную оболочку шатра | "the sledge on which the outer cover of the tent is carried" | "нарта, на которой пере- / возятъ наружную оболочку шатра" |
| кы́ткаw | ckt | proposed |  | искупительная жертва | "an expiatory sacrifice" | word for a sacrifice: "виду искупительная жертва (кы́ткаw), о чемъ въ данномъ случаѣ разсказчикъ" |
| ђе́ен-че́мђу-wа́ырђын | ckt | proposed |  | свирѣпостью | "savagery" (printed in the instrumental) | "Чукчи, слышавшіе этотъ разсказъ, тоже были удивлены, / какъ они говорили, свирѣпостью" |
| єнд̀і́w | ckt | proposed |  |  | a word of the phrase "my uncle has come" | in the sentence glossed "«мой дядя пришелъ»" |
| јэ́ті | ckt | proposed |  | пришелъ? | "have you come?", a question exchanged as a greeting, answered "yes, I have come!" | the greeting exchanged in many tales: "встрѣчаемыхъ въ точно такомъ же видѣ въ большомъ числѣ сказокъ" |
| ке́ткет-ӄамы́твак | ckt | proposed |  | мало ѣлъ |  | word of the Chukchi text: "ке́ткет-ӄамы́твак «мало ѣлъ». Способность переносить голодъ" |
| ре́ечһатја̂ | ckt | proposed |  | уничижительная форма отъ глагола і́іркын «быть» | "a contemptuous form of the verb і́іркын 'to be'", expressing the speaker's scorn | a form of a Chukchi verb: "уничижительная форма отъ глагола і́іркын / «быть»" |
| і́іркын | ckt | proposed |  | быть |  | the verb behind a form of the Chukchi text: "уничижительная форма отъ глагола і́іркын / «быть»" |
| Вы́lен-Омру́wђе | ckt | proposed |  | Сопливый Омрувія |  | a nickname: "«Сопливый Омрувія». Чукчи очень любятъ / другъ другу давать насмѣшливыя прозвища" |
| веlо́lђын | ckt | proposed |  | ухо | "ear" (properly); explained with the earmarks the Chukchee bite into their reindeer's ears | "Чукчи дѣлаютъ мѣтку на оленьемъ / ухѣ, выкусывая ее зубами" |
| ђэрэ́чэłін | ckt | proposed |  | соединились вмѣстѣ |  | "«соединились вмѣстѣ» говорится о стадахъ" |
| ађн-ары́lђаlатка | ckt | proposed |  | не позволяйте оленямъ ложиться |  | word of the Chukchi text on herding: "«не позволяйте оленямъ ложиться». Искус- / ство пастьбы оленей" |
| а̂нтајваlка́lӈы-ђыт | ckt | proposed |  | сдѣлаютъ тебѣ могильникъ изъ роговъ |  | "«сдѣлаютъ тебѣ могильникъ изъ роговъ». / Чукчи выламываютъ у каждаго убиваемаго оленя" |
| ајва́lкаl | ckt | proposed |  | темянную кость вмѣстѣ съ рогами | "the crown bone together with the antlers", broken out of every slaughtered reindeer and left at spring festival sites or piled on relatives' graves | "Чукчи выламываютъ у каждаго убиваемаго оленя темянную кость вмѣстѣ съ рогами, / что называется ајва́lкаl" |
| чіӄ-ӓму̂́lын | ckt | proposed |  | совершенно безсильный человѣкъ, рабъ |  | word of the Chukchi text: "«совершенно безсильный человѣкъ, рабъ». См. / выше" |
| ныкочера́ткөӄенат | ckt | proposed |  | игра въ карты | "card playing"; heads a note saying it is now very widespread among the Chukchi | "игра въ карты въ настоящее время / сильно распространена среди чукочъ" |
| ко́чер | ckt | proposed | Ко́чер |  |  | a Russian loan the book gives as Chukchi: "Карты по чукотски ко́чер отъ русскаго слова" |
| тѵ́мӈе-lа́јвѵlын | ckt | proposed |  | напрасно ходящій человѣкъ, бродяга |  | "«напрасно ходящій человѣкъ, бродяга». Это / названіе прилагается къ разряду людей" |
| ко́червеl | ckt | proposed |  | картежный проигрышъ |  | word of the Chukchi text: "«картежный проигрышъ». Ко́чер «карты»" |
| Ко́чер | ckt | proposed |  | карты |  | the Chukchi word for cards, repeated from the note before: "Карты по чукотски ко́чер отъ русскаго слова" |
| веl | ckt | proposed |  |  | not glossed alone: the weak stem of ві́lвіl, as it stands in ко́червеl "gambling loss at cards" | a stem inside a Chukchi compound: "веl / слабая основа отъ ві́lвіl" |
| ві́lвіl | ckt | proposed |  | всякое имущество, назначенное для торговли или пріобрѣтенное въ ней; покупательное средство | "any property meant for trade or got by it; a means of purchase" | "всякое имущество, назначенное для торговли или пріобрѣ- / тенное въ ней" |
| Татк-Омру́wђе | ckt | proposed |  |  | a man's name: Omruwge with his father's name, Tatk, put before it, like a Russian patronymic | a Chukchi with his father's name: "Первое имя принадлежитъ отцу Омрувіи" |
| Умэкэ̀т-һу́јһун | ckt | proposed |  | крѣпость собранія |  | "Чукчи такъ называютъ / Нижнеколымскъ, потому что купцы собираются туда" |
| ныlђа́аткөӄен | ckt | proposed |  | поставилъ загонъ изъ саней |  | "чукчи воздвигаютъ подковообразный загонъ изъ саней" |
| вінр̌ээс̧ӄі́ўl-і-ѵм | ckt | proposed |  | я (былъ) помогающимъ |  | word of the Chukchi text: "«я (былъ) помогающимъ». Поимка упряж- / ныхъ оленей" |
| ӄа́а-кынта́ырђын | ckt | proposed |  | оленное счастье | "reindeer luck", which the disapproval of the "outer deity" takes away | reindeer fortune, in a note on Chukchi custom: "отнимаетъ оленное счастье, ӄа́а-кынта́ырђын и приводитъ ихъ" |
| кынта̀-ва́ырђын | ckt | proposed |  | божество счастья |  | a deity named in the commentary: "«божество счастья», буквально «счастливое / бытіе»" |
| вааме́ты | ckt | proposed |  |  | not glossed alone: part of a phrase the commentary renders «на рѣку къ русскимъ я ушелъ» ("I went off to the river, to the Russians") | in the sentence glossed "«на рѣку къ русскимъ я / ушелъ»" |
| тан̀ӈе́ты | ckt | proposed |  |  | not glossed alone: part of a phrase the commentary renders «на рѣку къ русскимъ я ушелъ» ("I went off to the river, to the Russians") | in the sentence glossed "«на рѣку къ русскимъ я / ушелъ»" |
| ты́lӄӓтјӓ̂к | ckt | proposed |  |  | not glossed alone: part of a phrase the commentary renders «на рѣку къ русскимъ я ушелъ» ("I went off to the river, to the Russians") | closes the sentence glossed "«на рѣку къ русскимъ я / ушелъ»" |
| вэ́эмыlыт | ckt | proposed |  | порѣчане |  | "Чукчи поэтому и тѣхъ, и другихъ называютъ вэ́эмыlыт «порѣчане»" |
| та́н̀ӈытан | ckt kpy | proposed |  |  | a name that properly belongs to the Koryak, also to the Chuvan, and only later to the Russians | the Chukchi name applied to others: "Имя та́н̀ӈытан собственно принадлежитъ корякамъ, также чуванцамъ"; aligned with The Chukchee (as The Chukchee rules taˊn˙ñɪtan) |
| lе́е-та́н̀ӈыт | ckt | proposed |  | настоящіе таньги |  | the Chukchi name for the Koryak: "Въ частности коряки / называются lе́е-та́н̀ӈыт «настоящіе таньги»" |
| э́тэl/а́таl | ckt xcv | proposed |  | національное имя чуванцевъ | "the national name of the Chuvans" | the Chuvan self-name, with a vowel-harmony pair inside the Chukchi compound: "есть національное имя чуванцевъ" |
| Поӄо́с̧ӄан | ckt | proposed |  | селеніе Походское |  | "селеніе Походское на нижней Колымѣ въ 90 верстахъ отъ океана" |
| Поӄо́с̧ӄакен | ckt | proposed |  |  | not glossed alone: first word of the Chukchi name of the Pokhodsk viska (a side channel), a very fishy stream running into the Kolyma | the Chukchi name of the Pokhodsk stream: "Походской виски (Поӄо́с̧ӄакен вэ́эмӄӓј), въ Колыму" |
| вэ́эмӄӓј | ckt | proposed |  |  | not glossed alone: second word of the Chukchi name of the Pokhodsk viska (a side channel), a very fishy stream running into the Kolyma | the stream, in the same parenthesis: "впаденіи очень рыбной рѣчки, Походской виски" |
| таме́мlыӈа | ckt | proposed |  |  | not glossed: part of a mocking phrase that the Reindeer Chukchee apply to Russians and to the Maritime Chukchee | a mocking phrase: "Эта насмѣшка примѣ- / няется оленными чукчами не только къ русскимъ" |
| эм-є́ннӓ | ckt | proposed |  |  | not glossed: part of a mocking phrase that the Reindeer Chukchee apply to Russians and to the Maritime Chukchee | in the mocking phrase: "Эта насмѣшка примѣ- / няется оленными чукчами" |
| ныјэ́ђтэlӄӓэт | ckt | proposed |  |  | not glossed: part of a mocking phrase that the Reindeer Chukchee apply to Russians and to the Maritime Chukchee | closes the mocking phrase: "насмѣшка примѣ- / няется оленными чукчами не только къ русскимъ, но и къ приморскимъ чукчамъ" |
| пі̀н-тэкі́чһын | ckt | proposed |  | порошкообразное мясо |  | "это слово прилагается не къ мукѣ, какъ бы слѣдовало ожидать" |
| пі̀н-wу́ррын | ckt | proposed |  | подобное пеплу |  | "Для муки существуетъ особое опредѣленіе / пі̀н-wу́ррын — «подобное пеплу»" |
| Пі́мпі | ckt | proposed |  | пепелъ, порошокъ, ружейный порохъ | "ash, powder, gunpowder"; the word the root пін is taken from | the Chukchi word the root comes from: "откуда взятъ корень пін, обозначаетъ «пе- / пелъ, порошокъ, ружейный порохъ»" |
| аӈӄа́ђты | ckt | proposed |  |  | not glossed: part of a phrase of a tale; its note says the Lower Kolyma Russians took spring under-ice sealing from the Chukchi | the Chukchi text's phrase on a sealing trade: "Промыселъ / этотъ не въ очень давніе годы заимствованъ отъ чукочъ" |
| мыны́lӄӓнмык | ckt | proposed |  |  | not glossed: part of a phrase of a tale; its note says the Lower Kolyma Russians took spring under-ice sealing from the Chukchi | in the phrase of note 35: "этотъ не въ очень давніе годы заимствованъ отъ чукочъ" |
| кы́нмаl | ckt | proposed |  |  | not glossed: part of a phrase of a tale; its note says the Lower Kolyma Russians took spring under-ice sealing from the Chukchi | closes the phrase of note 35: "Русскіе нижнеколымчане / весною занимаются подледнымъ промысломъ тюленя" |
| ӄэ́ӈі-ку́прэн | ckt | proposed |  | искривленная сѣть |  | "Чукчи придали / такое названіе неводу" |
| ӄэӈі́ркын | ckt | proposed |  | ловить неводомъ, неводить | "to catch with a seine, to seine" | formed on the Chukchi root: "Отъ перваго корня образовано уже слово ӄэӈі́ркын «ловить неводомъ" |
| па́ј | ru | proposed |  |  |  | the sentence names it Russian: "па́ј — русское слово «пай»" |
| А́мче | ckt | proposed |  | Омчатъ | "Omchat"; a nickname the Chukchi gave Ivan Shkulev, a townsman of Pokhodsk | a nickname the Chukchi gave: "вище походскаго мѣщанина Ивана Шкулева, данное ему чукчами" |
| у́ттӓ | ckt | proposed |  |  | part of the phrase glossed “we will bar it with wood”, said of the weirs that close small rivers during the fish run | word of the Chukchi text: "«деревомъ перегородимъ». Порѣчане во / время хода рыбы" |
| мы̆ны́јпуђӓн | ckt | proposed |  |  | part of the phrase glossed “we will bar it with wood”, said of the weirs that close small rivers during the fish run | in the phrase of note 38: "Порѣчане во / время хода рыбы изъ мелкихъ рѣкъ" |
| чеłа́нкан | ckt | proposed |  | мелкая морская рыба изъ породы Salmo Coregonus | "a small sea fish of the Salmo Coregonus kind"; the Russians call it “sel’dyatka”, though it shares only its size with the herring | word of the Chukchi text, set beside the Russian name: "Русскіе / называютъ ее «сельдятка»" |
| куwіlі́ткуркын | ckt | proposed |  |  | part of a phrase at the line translated “sell in winter, grow rich”; the note says a worker on another’s net is often paid in a share of the catch | from the Chukchi text of note 40: "На нижней Колымѣ работ- / никъ на чужомъ неводѣ" |
| ӄӓђајмыча́wке̂ | ckt | proposed |  |  | part of a phrase at the line translated “sell in winter, grow rich”; the note says a worker on another’s net is often paid in a share of the catch | follows a Chukchi verb in the note on the text, explained by "никъ на чужомъ неводѣ очень часто вмѣсто платы получаетъ часть добычи" |
| меркычі́рђын | ckt | proposed |  | негодяй, мерзавецъ | "scoundrel, villain"; an oath, one of very few in Chukchi | "ругательство, равносильное / русскому «негодяй, мерзавецъ». Въ чукотскомъ языкѣ" |
| ме́ркычһіін | ckt | proposed | меркычі́рђын | негодяй, мерзавецъ | "scoundrel, villain"; an oath, one of very few in Chukchi | the second variant of the same oath: "Въ чукотскомъ языкѣ вообще очень мало руга-" |
| Упэ́нкэ-lѵ́мӈыl | ckt | proposed |  | Сказка объ Упэнкэ | "Tale of Upenke"; the title of a Chukchi tale | title of the Chukchi text, printed over "Сказка объ Упэнкэ." |
| ына́тыльгынъ | ckt | proposed |  | корень | "root"; one a woman goes out into the field to dig, in the tale of Upenke | in the Chukchi tale of Упэнкэ: "«Пусть я корень ына́тыльгынъ поищу, ягодъ соберу!»" |
| каӈера́lђын | ckt | proposed |  | мелкое ракообразное животное |  | "чукчи даютъ это имя безразлично / многимъ породамъ мелкихъ crustacea" |
| Кэ́lэ | ckt | proposed |  |  | the kele of the children’s tales, usually drawn as a stupid giant whom a man’s wits and shamanism defeat | the giant of the Chukchi tale, then "Чукчи называютъ его понта́ырынкен «любитель печени»" |
| ына́тыlђын | ckt | proposed |  | hedysarum obscurum | a plant whose root is dug | a plant named in the Chukchi tales, "Принеси мнѣ ына́тыlђын!"; the note adds "по опредѣленію Kjellman’a" |
| мынонто́ркын | ckt | proposed |  | печенки поѣлъ |  | a phrase of the Chukchi tale, in the note that goes on "Чукчи называютъ его понта́ырынкен «любитель печени»" |
| о́нмычыку | ckt | proposed |  |  | part of the phrase glossed “they are inside, in the cellar” | phrase of the Chukchi text, explained by "Въ чукотскихъ жилищахъ бываютъ ямы для храненія запасовъ" |
| нутэ́рђычыку | ckt | proposed |  |  | part of the phrase glossed “they are inside, in the cellar” | the pit of the same phrase: "Въ чукотскихъ жилищахъ бываютъ ямы для храненія запасовъ" |
| ва́ркыт | ckt | proposed |  |  | part of the phrase glossed “they are inside, in the cellar” | closes the Chukchi phrase glossed "«они внутри въ погребѣ»" |
| рэ́ӄу | ckt | proposed |  |  | part of an expression glossed literally “why again”, used to mean “thank God! excellent!” | an expression of the Chukchi text: "Выраженіе это упо- / требляется въ смыслѣ «слава Богу! отлично!»" |
| уwара́чын | ckt | proposed |  | крюкъ для подвѣшиванія котла надъ огнемъ |  | word of the Chukchi text, explained as "крюкъ для подвѣшиванія котла надъ огнемъ" |
| пеwра-ме́мыl | ckt | proposed |  | прыгающая нерпа |  | from the Chukchi tale, note on "«прыгающая нерпа». Ср. № 4" |
| ӄана́јоlђын | ckt | proposed |  | небольшая морская рыба изъ породы бычковъ |  | a fish named in the note on the Chukchi tale: "небольшая морская рыба изъ породы бычковъ" |
| II-ой | ru | proposed |  |  |  | a Russian ordinal ending on a numeral in the commentary: "(см. отдѣлъ II-ой). Съ другой" |
| е́lђар | ckt | proposed |  | песецъ | "Arctic fox"; shortened from е́lђы-рекока́lђын, “white fox” | word of the text taken down from a Chukchi ("Записано отъ чукчи Тынпу́урђын’а"), shortened per "«песецъ» сокращено изъ" |
| е́lђы-рекока́lђын | ckt | proposed |  | бѣлая лисица |  | the full word behind the shortened one in the Chukchi text: "«песецъ» сокращено изъ е́lђы-рекока́lђын «бѣлая / лисица»" |
| ко́lекат | ckt | proposed |  | длинное узкое корыто, выдолбленное изъ древеснаго ствола |  | word of the Chukchi tale: "длинное узкое корыто, выдолбленное изъ древеснаго / ствола" |
| һу́јһун | ckt | proposed |  | рубленный домъ, крѣпость, городъ |  | "Во время преж- / нихъ войнъ (ӓ̂кӓlыlэтэ́ђнык) чукчи" |
| ӓ̂кӓlыlэтэ́ђнык | ckt | proposed |  | Во время прежнихъ войнъ | "during the former wars" | the wars of the Chukchi: "Во время преж- / нихъ войнъ (ӓ̂кӓlыlэтэ́ђнык) чукчи" |
| һу́јһут | ckt | proposed |  | крѣпости | "forts"; stockades of upright logs built in the old wars, a name later passed to all Russian buildings | "чукчи, кромѣ обыкновенныхъ лѣтнихъ кожанныхъ" tents, built forts "которыя назывались һу́јһут" |
| рэ́lкун | ckt | proposed |  | внутреннее помѣщеніе чукотской спальной палатки |  | "внутреннее помѣщеніе чукотской спальной палатки" |
| коне́та | ckt | proposed |  |  | part of a phrase of a tale remarked on for its assonance, at the line translated “still riding on the horse, the woman still pursuing” | first word of a phrase of the Chukchi text: "Фраза / эта представляетъ созвучіе" |
| тыlэ́lын | ckt | proposed |  |  | part of a phrase of a tale remarked on for its assonance, at the line translated “still riding on the horse, the woman still pursuing” | within the quoted phrase of the Chukchi text: "эта представляетъ созвучіе, что мнѣ встрѣчалось еще два или три раза" |
| вэlэркіlэ́lын | ckt | proposed |  |  | part of a phrase of a tale remarked on for its assonance, at the line translated “still riding on the horse, the woman still pursuing” | ends the quoted phrase of the Chukchi text: "Фраза / эта представляетъ созвучіе" |
| тыјэ́тјӓ̂к | ckt | proposed |  | да, пришелъ! |  | the greeting answer in the tales, "отвѣтъ: ы! тыјэ́тјӓ̂к! — «да, пришелъ!»" |
| тыlэ́ӈэ | ckt | proposed |  | средство передвиженія |  | word of the Chukchi text: "«средство передвиженія», отглагольн. сущ. отъ Vb. med." |
| кӓттымӈыто́јђуун | ckt | proposed |  | вытащи кости |  | phrase of the Chukchi text glossed "«вытащи кости». Обычный на сѣверѣ спо-" |
| пы́ђпыђ | ckt | proposed |  | мѣшокъ изъ цѣльной шкуры тюленя |  | a sealskin bag of the text: "мѣшокъ изъ цѣльной шкуры тюленя, употребляемый также" |
| ні́ркын | ckt | proposed |  | чемоданъ | "suitcase", the local Russians’ name for it: a soft-dressed whole sealskin bag for belongings and clothes | set against the Russian name: "называется ні́ркын, у русскихъ / «чемоданъ»" |
| Ме́lђыр-ра́чвуӈкы | ckt | proposed |  | При состязаніи ружьемъ | "At a contest with guns"; the title of a Chukchi tale | title of the Chukchi text, printed over "При состязаніи ружьемъ." |
| мі́lђыр | ckt | proposed |  | ружье |  | word of the Chukchi text: "мі́lђыр «ружье», сокращено изъ" |
| мі́lђырыт | ckt | proposed |  | лукъ съ огнивомъ |  | the full form behind the Chukchi word: "сокращено изъ мі́lђырыт «лукъ съ огни- / вомъ»" |
| ве́lыlын | ckt | proposed |  | наперсточникъ |  | the percussion gun in the Chukchi list of guns, "называется ве́lыlын «наперсточникъ»" |
| че́ðыӄ | ckt | proposed |  | изворотъ |  | the Chukchi name of the Winchester: "«изворотъ» отъ внезапнаго поворота курка" |
| јыкырђа́ўlын | ckt | proposed |  | ротастый |  | "Такъ на- / зываютъ чукчи островитянъ Берингова пролива" |
| јыкы́рђын | ckt | proposed |  | ротъ |  | the root of the Chukchi nickname: "отъ јыкы́рђын «ротъ»" |
| че́ӄы-ја́а | ckt | proposed |  |  | part of a phrase of the tale of the shooting contest, at the line translated “very far off they hung a leaf, barely visible” | first word of a phrase of the Chukchi text, to be compared with "въ стрѣльбѣ братьевъ мстителей" |
| єннэ́н̀ | ckt | proposed |  |  | part of a phrase of the tale of the shooting contest, at the line translated “very far off they hung a leaf, barely visible” | within the quoted phrase of the Chukchi text: "сравнить искусство / въ стрѣльбѣ братьевъ мстителей" |
| кокоӈа́lђын | ckt | proposed |  |  | part of a phrase of the tale of the shooting contest, at the line translated “very far off they hung a leaf, barely visible” | within the same quoted phrase of the Chukchi text: "сравнить искусство / въ стрѣльбѣ братьевъ мстителей" |
| ныні́łітӄін | ckt | proposed |  |  | part of a phrase of the tale of the shooting contest, at the line translated “very far off they hung a leaf, barely visible” | ends the quoted phrase of the Chukchi text: "ныні́łітӄін; сравнить искусство" |
| мыlӄајӈаўчһа́т̀-һыт | ckt | proposed |  | вотъ мы тебя выстрѣлимъ! |  | threat in the Chukchi text, glossed "«вотъ мы тебя выстрѣлимъ!»" |
| Ве̂̀l-ора́wеðа-ва́ырђын | ckt | proposed |  | Обрядъ надъ покойникомъ | "Rite over the dead"; the first title of a Chukchi text | title of the Chukchi text, printed over "Обрядъ надъ покойникомъ. — Похороны." |
| Пана̀аlынlата́тірђын | ckt | proposed |  | Похороны | "Funeral"; the second title of a Chukchi text | second title of the Chukchi text, over "Обрядъ надъ покойникомъ. — Похороны." |
| ена́ђаl | ckt | proposed |  | лоскутокъ шкуры | "a scrap of hide"; the white piece edged with dog fur made at a funeral, later set by the master’s lamp and ritually fed | in the text taken down from a Chukchi: "лоскутокъ шкуры, по имени ена́ђаl), близко лампы помѣщаютъ" |
| кыlвэ́ј | ckt | proposed |  |  | a time or observance in spring at which a feast of antlers is held | in the Chukchi funeral text: "праздникъ роговъ, какъ будто весной во время кыlвэ́ј" |
| wѵ́lђы-на́lђын | ckt | proposed |  | тонкая шкура |  | note on the Chukchi funeral text: "лѣтняя шкура оленя / съ низкой шерстью" |
| эвірэ́ткӓ | ckt | proposed |  | не натираютъ ольхой |  | phrase of the Chukchi text, "«не натираютъ ольхой». При выдѣлываніи оленьихъ" |
| Ві́рвір | ckt | proposed |  | ольха |  | the alder in the note on the Chukchi text: "«ольха» / на крайнемъ сѣверовостокѣ имѣетъ видъ кустарника" |
| нінэтэlѵ́мђыӈӄін | ckt | proposed |  | дѣлаютъ капюшонъ |  | "Чукчи (въ отличіе отъ / коряковъ) свои мѣховыя рубахи шьютъ безъ капюшона" |
| lѵ́мђыlѵм | ckt | proposed |  | капюшонъ |  | the hood the Chukchi add, "lѵ́мђыlѵм «капюшонъ», / у русскихъ на Колымѣ «кокуль»" |
| пнаwко́очһын | ckt | proposed |  | мѣшокъ для храненія оселка пна́wкун |  | bag of the Chukchi funeral outfit: "«мѣшокъ для храненія оселка пна́wкун»" |
| пна́wкун | ckt | proposed |  | оселка | "whetstone"; a small one carried in a little bag, on a man’s belt or a woman’s breast | the whetstone in the Chukchi funeral outfit: "мѣшочекъ вмѣстѣ съ небольшимъ оселкомъ" |
| рама́wђочһын | ckt | proposed |  | кисетъ |  | word of the Chukchi funeral text: "«кисетъ», буквально «мѣшочекъ для (храненія) крошеннаго (табаку)»" |
| а̂́ттыс̧ӄӓтуlӄӓј | ckt | proposed |  | кусочекъ собачины |  | "Чукчи обши- / ваютъ свои мѣховыя одежды узкой полоской собачьяго мѣха" |
| а̂́ттыс̧ӄӓн | ckt | proposed |  | край собачины | "edge of dog-skin"; the fur edging of clothing, so called even when it is of otter or wolverine | the Chukchi name of the fur edging: "называется просто «край собачины» а̂́ттыс̧ӄӓн" |
| рено́lђын | ckt | proposed |  |  | part of the phrase glossed “they open the side wall of the tent”, done so that the dead cannot find the entrance | phrase of the Chukchi funeral text, "«боковую стѣну шатра раскрываютъ»" |
| ненаты́łопӄен | ckt | proposed |  | боковую стѣну шатра раскрываютъ |  | ends the phrase of the Chukchi text glossed "«боковую стѣну шатра раскрываютъ»" |
| тӈа́ырђеты | ckt | proposed |  | въ сторону разсвѣта |  | note on the Chukchi tent: "дверь чукотскаго шатра всегда обращена / тӈа́ырђеты «въ сторону разсвѣта»" |
| э́wкэw | ckt | proposed |  | лѣвый олень упряжки |  | word of the Chukchi funeral text: "«лѣвый олень упряжки». Правый олень называется" |
| ђаӄа́нӄор | ckt | proposed |  | Правый олень | "the right reindeer" of a driving team | the Chukchi name of the right deer: "Правый олень называется / ђаӄа́нӄор" |
| ђаӄа́нд̀е | ckt | proposed |  |  | the name for the two reindeer of a driving team together | name for both deer of the team: "а оба вмѣстѣ ђаӄа́нд̀е или" |
| ђэӄэнр̌э́т | ckt | proposed |  |  | the name for the two reindeer of a driving team together | the other name for the pair: "а оба вмѣстѣ ђаӄа́нд̀е или ђэӄэнр̌э́т" |
| ӄаа́нмі | ckt | proposed |  | убитый олень | "killed reindeer"; shortened from ӄаа́нміо | word of the Chukchi funeral text: "сокращено изъ ӄаа́нміо »убитый олень»" |
| ӄаа́нміо | ckt | proposed |  | убитый олень |  | the full form behind the word of the Chukchi text: "сокращено изъ ӄаа́нміо »убитый олень»" |
| пэнэ̀эlынlэтэ́тыlын | ckt | proposed |  | предводитель погребальнаго кортежа | "leader of the funeral procession"; he rides to the grave astride the corpse on its sledge | leader of the funeral train in the Chukchi rite: "предводитель погребальнаго кортежа, пэнэ̀эlынlэтэ́тыlын" |
| lэwті́lђын | ckt | proposed |  | головная часть оленьей сбруи |  | word of the Chukchi funeral text: "«головная часть оленьей сбруи». Вмѣсто удилъ" |
| ђа́тты | ckt | proposed |  | га́тка | "gatka", a Russian word for the Chukchi adze used instead of an axe, with a small light iron blade set crosswise | the Chukchi adze: "Чукчи для обтесыванія дерева вмѣсто топора / употребляютъ поперечное желѣзное тесло" |
| га́тка | ru | proposed |  | чукотское тесло, употребляемое вмѣсто топора | "a Chukchi adze used instead of an axe" | the Russian word given to gloss the Chukchi one: "Ђа́тте «га́тка» — чукотское тесло" |
| га́токъ | ru | proposed |  |  | a case form of the Russian га́тка, the Chukchi adze | Russian genitive plural of the gloss word in running prose: "чукчи сами не умѣютъ выковывать га́токъ" |
| га́тки | ru | proposed |  |  | a case form of the Russian га́тка, the Chukchi adze | the Russian gloss word declined in running prose: "придавая имъ форму га́тки" |
| ӄо̀р-ачо́оlђын | ckt | proposed |  | мочепріемникъ для оленей |  | "«мочепріем- / никъ для оленей». Многіе (но не всѣ) олени любятъ мочу. Чукчи основали" |
| ђы́ðе-ӄа́ат | ckt | proposed |  | жадные къ мочѣ олени | "reindeer greedy for urine"; they are less shy of people, and are tamed with it | the tamed deer in the Chukchi system: "жадные къ мочѣ олени, ђы́ðе-ӄа́ат" |
| јара́кен | ckt | proposed |  |  | first word of јара́кен эчу́уlђыт, glossed “domestic urine receptacles”, which hold a larger store | first word of the Chukchi name for "«домашніе моче- / пріемники»" |
| эчу́уlђыт | ckt | proposed |  | домашніе мочепріемники |  | the Chukchi name glossed "«домашніе моче- / пріемники»" |
| бо́льшее | ru | proposed |  |  |  | a Russian word of the commentary prose: "въ которые собираютъ бо́льшее количество мочи" |
| кэђынмі́lђын | ckt | proposed |  | петля возжей |  | word of the Chukchi funeral text: "«петля возжей», надѣваемая на кисть руки" |
| ро́рат | ckt | proposed |  | четвертый желудокъ оленя |  | "«четвертый желудокъ оленя». Чукчи начиняютъ его" |
| пана́аlу-wа́н̀вук | ckt | proposed |  | на мѣсто (назначенное) для покойника |  | phrase of the Chukchi funeral text: "«на мѣсто (назначенное) для покойника»" |
| кы́мыl | ckt | proposed |  | костный мозгъ |  | word of the Chukchi funeral text: "кы́мыl «костный мозгъ». Въ сыромъ и вареномъ видѣ" |
| ныпіlђычві́ӄін | ckt | proposed |  | перерѣзываютъ горло |  | word of the Chukchi funeral text: "«перерѣзываютъ горло». Перерѣзываніе горла / у трупа" |
| кэlэ́ну | ckt | proposed |  | злого духа | "an evil spirit"; what the dead may come back as | the evil spirit in the note on Chukchi funeral custom: "возможности его возвращенія въ видѣ злого / духа — кэlэ́ну" |
| ђы́нмыlкін | ckt | proposed |  |  | first word of a phrase of the funeral text, explained by the sticks laid at the dead man’s feet to lengthen his legs | first word of a phrase of the Chukchi funeral text: "Палки кладутъ у ногъ / покойника" |
| ту́wђо | ckt | proposed |  |  | not glossed: part of a phrase of a text; its note says sticks are laid at a dead man's feet to make his legs longer | within the phrase of the Chukchi funeral text: "и т. д. Палки кладутъ у ногъ" |
| ва́ревар | ckt | proposed |  |  | not glossed: part of a phrase of a text; its note says sticks are laid at a dead man's feet to make his legs longer | ends the quoted phrase of the Chukchi funeral text: "ва́ревар и т. д. Палки кладутъ у ногъ" |
| ју́рӓӄ | ckt | proposed |  |  | not glossed alone: part of a phrase the commentary renders «быть можетъ, тунгусы возьмутъ» ("perhaps the Tungus will take it") | first word of a Chukchi phrase about the Tungus, glossed "«быть можетъ, тунгусы возьмутъ»" |
| ӄаара́мӄа | ckt | proposed |  |  | not glossed alone: part of a phrase the commentary renders «быть можетъ, тунгусы возьмутъ» ("perhaps the Tungus will take it") | the Tungus named inside the Chukchi phrase "«быть можетъ, тунгусы возьмутъ»", offerings being left "чукчами на могилахъ" |
| нэ́јмітјӓ̂н | ckt | proposed |  | быть можетъ, тунгусы возьмутъ |  | ends the Chukchi phrase glossed "«быть можетъ, тунгусы возьмутъ»" |
| тыу́јђын | ckt | proposed |  | роговая колотушка |  | word of the Chukchi funeral text: "«роговая колотушка». Она имѣетъ видъ тонкаго" |
| ры́ррыӄађте | ckt | proposed |  |  | not glossed alone: part of a phrase the commentary renders «ниточки на руки навиваютъ» ("they wind little threads on their arms") | first word of a phrase of the Chukchi text: "Чукчи вообще носятъ на рукѣ въ видѣ амулета тонкій ремешокъ" |
| мынђе́пу | ckt | proposed |  |  | not glossed alone: part of a phrase the commentary renders «ниточки на руки навиваютъ» ("they wind little threads on their arms") | within the phrase glossed "«ниточки на руки на- / виваютъ». Чукчи вообще" |
| ныјпа́тӄенат | ckt | proposed |  | ниточки на руки навиваютъ |  | ends the phrase of the Chukchi text glossed "«ниточки на руки на- / виваютъ»" |
| аwчѐр-пыlвы́нтын | ckt | proposed |  | пробитое желѣзо |  | word of the Chukchi funeral text: "«пробитое желѣзо» — кусочекъ котельной" |
| а̂lђа́тты | ckt | proposed |  | топоръ |  | word of the Chukchi text, "»топоръ« изъ а̂́lып-ђа́тты — «тесло для долбленія»" |
| а̂́lып-ђа́тты | ckt | proposed |  | тесло для долбленія |  | the source compound of the Chukchi word for axe: "изъ а̂́lып-ђа́тты — «тесло для долбленія»" |
| кука̀т-а̂lа́ђђеӄај | ckt | proposed |  | двѣнадцатиперстную кишку | "duodenum", named among foods | first of the Chukchi names of food in the funeral text: "Оленьи кишки чукчи / сушатъ на солнцѣ" |
| пану́wђеӄај | ckt | proposed |  | прямую кишку | "rectum", named among foods | second of the listed Chukchi names of food: "прямую кишку, настоящее сушеное мясо». Оленьи кишки чукчи" |
| lы́е-кука́төlӄај | ckt | proposed |  | настоящее сушеное мясо | "real dried meat" | in the Chukchi-text note glossed "настоящее сушеное мясо»"; "Оленьи кишки чукчи / сушатъ на солнцѣ" |
| копкаче́пу | ckt | proposed |  |  | not glossed alone: part of a phrase the commentary renders «вмѣстѣ съ основною костью выламываютъ темя» ("they break out the crown together with the base bone") | phrase from the Chukchi tale, "«вмѣстѣ съ основною костью вы- / ламываютъ темя»" |
| највара́wка̂н | ckt | proposed |  |  | not glossed alone: part of a phrase the commentary renders «вмѣстѣ съ основною костью выламываютъ темя» ("they break out the crown together with the base bone") | "копкаче́пу највара́wка̂н «вмѣстѣ съ основною костью вы- / ламываютъ темя»" |
| јэ́ђіlђын | ckt | proposed |  | сухожилія ногъ |  | in the commentary to the Chukchi tale: "јэ́ђіlђын «сухожилія ногъ». Ихъ употребляютъ въ сыромъ" |
| аўнра́lын | ckt | proposed |  |  | not glossed alone: part of a phrase the commentary renders «хозяинъ дѣлаетъ праздникъ роговъ» ("the master holds the antler festival") | "ныкіlвэ́јӄін «хозяинъ дѣлаетъ праздникъ роговъ" … "когда у оленей падаютъ рога. Чукчи" |
| ныкіlвэ́јӄін | ckt | proposed |  | хозяинъ дѣлаетъ праздникъ роговъ |  | "аўнра́lын ныкіlвэ́јӄін «хозяинъ дѣлаетъ праздникъ роговъ" |
| кі́lвэј | ckt | proposed |  | праздникъ роговъ |  | "весной, когда у оленей падаютъ рога. Чукчи / собираютъ всѣ упавшіе рога" |
| чѵмӈа̀-ке́lвај | ckt | proposed |  | бычачій праздникъ роговъ |  | a Chukchi herders' feast: "Когда у всѣхъ быковъ уцадутъ рога, устраивается чѵмӈа̀-ке́lвај" |
| рэ́wкут | ckt | proposed |  |  |  | "устраивается второй праздникъ рэ́wкут / -кі́lвэј «важеночій праздникъ»" |
| тан̀ӈа́прытын | ckt | proposed |  | Упавшіе оленьи рога | "shed reindeer antlers" | in the Chukchi account of the feast: "Упавшіе оленьи / рога называются тан̀ӈа́прытын" |
| Јакө́нне-lѵ́мӈыl | ckt | proposed | Јако́нне-lѵ́мӈыl |  |  | title of a Chukchi tale: "Записано отъ чукчи Ђа́ðє на урочищѣ Сухарномъ осенью 1897 г." |
| Чукэ́ђређ | ckt | proposed | Чукэ́ђрэђ |  |  | a person in the Chukchi tale: "два брата Lаwтыlыwа́lын и Чукэ́ђређ" |
| Чукэ́ђрэђ | ckt | proposed |  |  | a man's name: a Chukchi warrior of the legends of the fight against Jakunnin and the "real Tanñit" | a Chukchi warrior: "Lаwтыlыwа́lын, Чукэ́ђрэђ и Чы́мкыl обыкновенно пріуро- / чиваются къ борьбѣ" |
| Ђа́ðє | ckt | proposed |  |  | a man's name: the Chukchi teller from whom a number of the texts were taken down | the teller: "Записано отъ чукчи Ђа́ðє на урочищѣ Сухарномъ осенью 1897 г." |
| а̂ӄа̀-тэі́ӈ̀ыlын | ckt | proposed |  | худо убивающій |  | an epithet in the Chukchi tale: "Здѣсь Јӓку́ннін названъ а̂ӄа̀-тэі́ӈ̀ыlын / «худо убивающій»" |
| та̀канlата́тыlыт | ckt | proposed |  | несущіе запасъ |  | "та̀канlата́тыlыт «несущіе запасъ». Чукотскіе витязи" |
| му́утӓ | ckt | proposed |  | обозомъ | "baggage train" (printed in the instrumental), which carried the Chukchi warriors' supplies | of the Chukchi warriors' supplies: "должны были перевозиться обозомъ (му́утӓ)" |
| э́ккэlӄӓl | ckt | proposed |  | пріемный сынъ, пасынокъ |  | lemma from the Chukchi tale's notes: "э́ккэlӄӓl «пріемный сынъ, пасынокъ»" |
| мы́рђэw | ckt | proposed |  | панцырь |  | "мы́рђэw «панцырь». У чукотскихъ воиновъ были въ употре- / бленіи панцыри" |
| По́ђтыlыт | ckt | proposed |  | сидячихъ коряковъ | "the settled Koryak" (printed in the genitive), whose smiths probably forged the iron plates of armour | left unmarked beside the people it names: "выковывались кузнецами сидячихъ коряковъ (По́ђтыlыт)" |
| эм-чэ́јвӓ | ckt | proposed |  |  | not glossed alone: part of a phrase the commentary renders «бѣгутъ пѣшкомъ» ("they run on foot") | phrase from the Chukchi tale: "эм-чэ́јвӓ кыlа́ўркыт «бѣгутъ пѣшкомъ»" |
| кыlа́ўркыт | ckt | proposed |  | бѣгутъ пѣшкомъ |  | "эм-чэ́јвӓ кыlа́ўркыт «бѣгутъ пѣшкомъ». Казаки дѣйствительно" |
| Е́тоӄон | ckt | proposed |  |  | not glossed alone: part of a phrase the commentary renders «не выстрѣлимъ ли?» ("shall we not shoot?") | speech in the Chukchi tale: "Е́тоӄон мыныlӄӓјӈэ́wкӓ̂н «не выстрѣлимъ ли?»" |
| мыныlӄӓјӈэ́wкӓ̂н | ckt | proposed |  | не выстрѣлимъ ли? |  | "мыныlӄӓјӈэ́wкӓ̂н «не выстрѣлимъ ли?» Но обыкно- / венно выстрѣлъ" |
| Е́урђын | ckt | proposed | Е́ырђын |  |  | "а молодому / воину по имени Е́урђын или Е́ырђын" |
| Е́ырђын | ckt | proposed |  |  | a man's name: the young warrior to whom the shot that struck Jakunnin is usually ascribed | the text places him: "стоитъ чукотскій парень / Е́ырђын съ лукомъ въ рукахъ" |
| Ӓ̂ӄӓlыlэ́ткін | ckt | proposed |  |  | not glossed alone: first word of the heading Ӓ̂ӄӓlыlэ́ткін пы́ӈыl ("a tale of the times of war") over tales of the wars with the Tanñit; derived from ӓ̂ӄӓlыlэ́эркын «враждебно нападать» ("to attack as an enemy") | heading of war tales taken from Chukchi: "Ӓӄӓlыlэ́ткін пы́ӈыl называются вообще всѣ разсказы / изъ времени войнъ съ таньгами" |
| Ӓӄӓlыlэ́ткін | ckt | proposed | Ӓ̂ӄӓlыlэ́ткін |  |  | "Ӓӄӓlыlэ́ткін пы́ӈыl называются вообще всѣ разсказы / изъ времени войнъ съ таньгами" |
| ӓ̂ӄӓlыlэ́эркын | ckt | proposed |  | враждебно нападать |  | the verb the tales' heading comes from: "отъ ӓ̂ӄӓlыlэ́эркын «враждебно нападать»" |
| ӓ̂ӄӓ̀-тэі́н̀ӈыlын | ckt | proposed | а̂ӄа̀-тэі́ӈ̀ыlын |  |  | cross-reference to a word of the Chukchi tale: "ӓ̂ӄӓ̀-тэі́н̀ӈыlын стр. 1 и а̂ӄа̀-мара́wкы стр. 27" |
| а̂ӄа̀-мара́wкы | ckt | proposed |  |  |  | cross-reference to the Chukchi tales: "а̂ӄа̀-мара́wкы стр. 27" |
| Ма̀јӈ-а́рђырђы-тађнынӄа́ткен | ckt | proposed |  | Временъ великой болѣзни | "of the time of the great sickness"; from the title of tale No. 17, before пы́ӈыl | title of a text taken from a Chukchi: "Записано отъ чукчи Ђа́ðє на урочищѣ Сухарномъ осенью 1897 г." |
| нымытва́lын | ckt | proposed |  | человѣкѣ, живущемъ на стойбищѣ | "a man living at a camp"; what the Chukchee speak of in corresponding tales where Tungus-Yukaghir ones have a lone man wandering with no shelter | "какъ чукчи въ соотвѣтственныхъ случаяхъ говорятъ о нымытва́lын" |
| Ђа́lђа-ӈа̀w-ка́lє | ckt | proposed |  | птичья женщина Кэ́lє |  | the spirit in the Chukchi tale: "Ђа́lђа-ӈа̀w-ка́lє «птичья женщина Кэ́lє»" |
| ја́ар-рыlђы́łыӈын | ckt | proposed |  | задній палецъ |  | in the notes to the Chukchi tale: "ја́ар-рыlђы́łыӈын буквально «задній палецъ», мизинецъ" |
| а́рыłыӈын | ckt | proposed |  | «толстый палецъ руки; всякій боковой отростокъ» … Большой палецъ рукавицы | "the thick finger of the hand; any side offshoot"; also "the thumb of a mitten" | "Большой палецъ рукавицы (русско-колымское нарѣчіе), по чукотски / а́рыłыӈын" |
| ве́lын | ckt | proposed |  |  |  | first half of the compound for the forefinger: "ве́lын / -рыlђы́łыӈын «палецъ для надѣванія наперстка»" |
| рыlђы́łыӈын | ckt | proposed |  |  |  | second half of the compound for the forefinger: "-рыlђы́łыӈын «палецъ для надѣванія наперстка», т. е. указательный палецъ" |
| Меlо̀та-lѵ́мӈыl | ckt | proposed |  | Заячья сказка | "a hare tale"; the title of tale No. 19 | title of a tale: "Записано отъ чукчи Ђа́ðє на урочищѣ Сухарномъ осенью 1897 г. / Заячья сказка." |
| мача́кыlђын | ckt | proposed |  | небольшое кустарниковое растеніе | "a small shrubby plant", from whose branches the Chukchee make coarse mats to lay under the skins in the sleeping-tent | "мача́кыlђын — небольшое кустарниковое растеніе, изъ вѣтвей / котораго чукчи между прочимъ дѣлаютъ" |
| ам-јомр-ө́ттөөт | ckt | proposed |  |  | in ам-јомр-ө́ттөөт нінэрэ́тӄін «приноситъ только тальникъ» ("brings only willow"), said in the hare tale | phrase from the Chukchi tale: "ам-јомр-ө́ттөөт нінэрэ́тӄін «приноситъ только тальникъ»" |
| нінэрэ́тӄін | ckt | proposed |  | приноситъ только тальникъ |  | "нінэрэ́тӄін «приноситъ только тальникъ»" |
| јо́мыр | ckt | proposed |  | кора тальничнаго корня | "the bark of the willow root", eaten by hares and by the Chukchee | "«кора тальничнаго корня» составляетъ пищу не только для зайцевъ" … "Чукчи до сихъ поръ употребляютъ ее" |
| Lэ́јwѵlын | ckt | proposed |  | бродяга |  | a name the tales give an animal: "волкъ Lэ́јwѵlын «бродяга», медвѣдь Мэwэ́тчы" |
| Мэwэ́тчы | ckt | proposed |  | живущій подъ яромъ |  | "медвѣдь Мэwэ́тчы / «живущій подъ яромъ»" |
| вѐl-а̂́тты-ђытка́lђӓӄај | ckt | proposed |  | гнилая собачья ножка |  | phrase from the Chukchi tale: "вѐl-а̂́тты-ђытка́lђӓӄај «гнилая собачья ножка»" |
| раlӄа́ӈын | ckt | proposed |  | ночевище |  | "раlӄа́ӈын «ночевище», — мѣсто, гдѣ стоялъ шатеръ" |
| Кэ́јӈу-wі́lу-э́рмэчын | ckt | proposed |  | Медвѣжье Ухо богатырь | "Bear's Ear the hero"; the title of tale No. 20 and the name of its hero | title of a tale: "Записано отъ чукчи Баде на урочищѣ Сухарномъ осенью 1897 г." |
| кавра́lын | ckt | proposed |  |  | in the tale of Bear's Ear, the word for the visiting rival hero who runs away on seeing Bear's Ear's strength | in the Chukchi tale: "Камень схватилъ / одной рукой, внизъ со скалы швырнулъ далеко!... Убѣжалъ кавра́lын" |
| га́нр̌а | eve | proposed |  |  |  | second half of the line-broken name, the Lamut name for the bear: "Ламуты считаютъ чернаго / медвѣдя въ числѣ своихъ предковъ" |
| Торга́нр̌а | eve | proposed |  |  | an ancestor of the Lamut, with a bear's face, a shaggy body and a bear's strength; they call the black bear his maternal uncle | "Ламуты считаютъ чернаго / медвѣдя въ числѣ своихъ предковъ" … "Этотъ Торга́нр̌а имѣлъ лицо медвѣдя" |
| Чэ́ђтун | ckt | proposed |  | поселокъ на Ледовитомъ побережьѣ, недалеко отъ Берингова пролива | "a settlement on the Arctic coast, not far from Bering Strait" | a settlement in the Chukchi tale: "Чэ́ђтун — поселокъ на Ледовитомъ побережьѣ" |
| ым-ку̀w-че́мӈота | ckt | proposed |  | отъ обширнаго духа | "from a vast spirit"; a boasting phrase of the hero in the tale of Bear's Ear | phrase from the Chukchi tale: "ым-ку̀w-че́мӈота, мэ́јӈы-lі́нlіӈӓ «отъ обширнаго духа" |
| мэ́јӈы-lі́нlіӈӓ | ckt | proposed |  | отъ великаго сердца | "from a great heart"; a boasting phrase of the hero in the tale of Bear's Ear | "мэ́јӈы-lі́нlіӈӓ «отъ обширнаго духа, отъ / великаго сердца»" |
| ђѵмыwмі́ткін | ckt | proposed |  |  | in a Chukchee herder's phrase ђѵмні́н ђѵмыwмі́ткін ӄаат «у меня оленей (достаточно) по моимъ потребностямъ» ("I have reindeer enough for my needs"), meaning very few | a Chukchi herder's saying: "ђѵмні́н ђѵмыwмі́ткін ӄаат «у меня оленей" |
| ӄаат | ckt | proposed |  |  | in a Chukchee herder's phrase ђѵмні́н ђѵмыwмі́ткін ӄаат «у меня оленей (достаточно) по моимъ потребностямъ» ("I have reindeer enough for my needs"), meaning very few | "ђѵмыwмі́ткін ӄаат «у меня оленей / (достаточно) по моимъ потребностямъ»" |
| перка́пер | ckt | proposed |  | «кекуръ» … каменный столбъ причудливой формы | "kekur", a stone pillar of fantastic shape, on mountain spurs and coastal cliffs; the Chukchee take such pillars to be petrified people | "Кекуръ, по чукотски перка́пер, — каменный столбъ причудливой формы" |
| Ы́lв-енатчы́ырђын | ckt | proposed |  | Обрядъ при убиваніи дикихъ оленей | "rite at the killing of wild reindeer"; the title of text No. 21 | title of a text on the Chukchi rite: "Оленные чукчи относятся съ особеннымъ / вниманіемъ къ дикимъ оленямъ" |
| паlкомра́lђын | ckt | proposed |  | корень осоки | "sedge root", eaten by the Chukchee and mixed into the soup at the rite | "паlкомра́lђын — корень осоки, тоже употребляемый въ пищу чукчами" |
| попо́каlђын | ckt | proposed |  | одинъ изъ съѣдобныхъ корней … «сладкій корень» | "one of the edible roots" used by the Chukchee; the "sweet root" of the Kolyma Russians (Claytonia acutifolia) | a root in the Chukchi texts: "паlкомра́lђын — корень осоки, тоже употребляемый въ пищу чукчами. / попо́каlђын см. № 1" |
| тынпе́рет | ckt | proposed |  | кусочки кишекъ … «схваченное съ роговъ» | "pieces of gut"; shortened from ры́тын-пе́рет, "snatched from the antlers": at the rite dried gut is hung on the antlers and snatched by the people | in the Chukchi account of the rite: "недавніе / кусочки кишекъ называются тынпе́рет" |
| ты́нвај | ckt | proposed |  |  | the name given to the calf killed at the rite of the wild-reindeer killing | in the Chukchi account of the rite: "При этомъ имя / (этому) теленку — ты́нвај" |
| мӈік | ckt | proposed |  |  | a Chukchee rite held at irregular intervals, a kind of funeral feast over the game brought home | a rite in a text taken from a Chukchi: "раскраиваютъ, какъ во время обряда мӈік"; "ӄӓӈу́р мӈі́кін «какъ во время обряда мӈік»" |
| эw | ckt | proposed |  |  | a cry sung by all at the rite with the reindeer heads, an old chant of the ancestors | the ritual chant in the Chukchi account: "«эw, эw, эw, эw!» Старинный напѣвъ предковъ употребляютъ" |
| Ка́ўно | ckt | proposed |  |  | a man's name: a Chukchee from whom tales were taken down on the Molonda and Oloy rivers | the teller: "Записано на р. Молондѣ отъ чукчи Ка́ўно" |
| Енатчы́ырђын | ckt | proposed |  |  | a rite; the author derives it from the verb інэтчы́ркын «исполнять обрядъ при осеньемъ убиваніи дикихъ оленей» ("to perform the rite at the autumn killing of wild reindeer") | "Енатчы́ырђын отъ Vb. М. інэтчы́ркын «исполнять обрядъ" … "Оленные чукчи относятся" |
| інэтчы́ркын | ckt | proposed |  | исполнять обрядъ при осеньемъ убиваніи дикихъ оленей |  | "інэтчы́ркын «исполнять обрядъ / при осеньемъ убиваніи дикихъ оленей»" |
| кынта́ырђын | ckt | proposed |  |  | in ӄо́рен кынта́ырђын «оленьей удачи» ("of reindeer luck"), of which the wild reindeer coming in autumn are the chief part | in the notes to the Chukchi rite: "составляютъ главную часть ӄо́рен кынта́ырђын «оленьей удачи»" |
| ајӈа́ма | ckt | proposed |  |  | in ајӈа́ма ыlвыlу́ «во время течки дикихъ оленей» ("during the rut of the wild reindeer") | phrase from the Chukchi text: "ајӈа́ма ыlвыlу́ «во время течки дикихъ оленей»" |
| эјӈэ́ркын | ckt | proposed |  | испускать звуки, свойственные каждой породѣ животныхъ … «бѣгаться, предаваться течкѣ» | "to utter the sounds proper to each kind of animal"; hence also "to be in rut" | "эјӈэ́ркын / собственно испускать звуки, свойственные каждой породѣ животныхъ" |
| вэ̀lв | ckt | proposed |  |  |  | in the example of the Chukchi verb: "напр. вэ̀lв / -эјӈэ́ркын «каркать» (по вороньему)" |
| ӄа-ајӈа́ркын | ckt | proposed |  | хранѣть |  | "ӄа-ајӈа́ркын «хранѣть» (по оленьи)" |
| ра̀-ђро́lмык | ckt | proposed |  | вокругъ задней части шатра |  | "ра̀-ђро́lмык собственно «вокругъ задней части шатра»" |
| ђро́lмык | ckt | proposed |  | вокругъ |  | "ђро́lмык / буквально «вокругъ» отъ Vb. А. ђру́lмыркын" |
| ђру́lмыркын | ckt | proposed |  | обойти вокругъ |  | the source verb of the word in the Chukchi text: "отъ Vb. А. ђру́lмыркын «обойти вокругъ»" |
| ъмычычо́ӈет | ckt | proposed |  | постоянно |  | "ъмычычо́ӈет «постоянно», быть можетъ изъ ъмыlо́ ӓ̂lо́ӈет" |
| ӓ̂lо́ӈет | ckt | proposed |  | во всѣ дни |  | "быть можетъ изъ ъмыlо́ ӓ̂lо́ӈет / «во всѣ дни»" |
| рі́lӓӄ-а̂́ттым | ckt | proposed |  | спинная кость, спинной хребетъ |  | lemma from the Chukchi text: "рі́lӓӄ-а̂́ттым «спинная кость, спинной хребетъ»" |
| кеlпа́lђын | ckt | proposed |  | широкая часть оленьяго рога, лопасть | "the broad part of a reindeer antler, the blade", usually forming the middle branch | in the notes to the Chukchi text: "кеlпа́lђын и кыlпа́lђын — широкая часть оленьяго рога" |
| кыlпа́lђын | ckt | proposed | кеlпа́lђын |  |  | "и кыlпа́lђын — широкая часть оленьяго рога, лопасть" |
| е́нђырђын | ckt | proposed |  | переднее тонкое развѣтвленіе, направленное къ оленьему носу | "the thin front branch, pointing toward the reindeer's nose", of an antler | an antler part in the same notes: "е́нђырђын — переднее тонкое раз- / вѣтвленіе" |
| э́јӈытым | ckt | proposed |  | къ оленьему носу | "toward the reindeer's nose"; said of the front branch of the antler | "вѣтвленіе, направленное къ оленьему посу э́јӈытым" |
| ајка́lђын | ckt | proposed |  | заднее развѣтвленіе | "the rear branch" of a reindeer antler | an antler part in the same notes: "ајка́lђын — заднее развѣт- / вленіе" |
| lу̂́lӄӓl | ckt | proposed |  |  | in the phrases lу̂́lӄӓl ыlві́н і́рӓ нена́реӄен «оленье лицо покрываютъ одеждой» ("the reindeer's face is covered with clothing") and lу̂́lӄӓl ъмыlо́ му́łымуl «лицо совсѣмъ кровь» ("the face all blood") | phrase from the Chukchi texts: "lу̂́lӄӓl ыlві́н і́рӓ нена́реӄен «оленье лицо покрываютъ одеждой»" |
| ыlві́н | ckt | proposed |  |  | in lу̂́lӄӓl ыlві́н і́рӓ нена́реӄен «оленье лицо покрываютъ одеждой» ("the reindeer's face is covered with clothing"), and in ыlві́н енатчы́ырђын, the rite of text No. 21 at the killing of wild reindeer | "ыlві́н енатчы́ырђын, описываемымъ въ предлагаемомъ текстѣ" |
| і́рӓ | ckt | proposed |  |  | in lу̂́lӄӓl ыlві́н і́рӓ нена́реӄен «оленье лицо покрываютъ одеждой» ("the reindeer's face is covered with clothing") | in the sentence "ыlві́н і́рӓ нена́реӄен «оленье лицо покрываютъ одеждой»" |
| нена́реӄен | ckt | proposed |  |  | in lу̂́lӄӓl ыlві́н і́рӓ нена́реӄен «оленье лицо покрываютъ одеждой» ("the reindeer's face is covered with clothing") | "і́рӓ нена́реӄен «оленье лицо покрываютъ одеждой»" |
| wуты́чһын | ckt | proposed |  | кухлянка |  | lemma from the Chukchi text: "wуты́чһын «кухлянка», — мужской верхній балахонъ" |
| а́чһыта | ckt | proposed |  |  | in а́чһыта нінэ́рріlӄін, explained as «убитыхъ оленей кладутъ рядомъ позади шатра» ("the killed reindeer are laid side by side behind the tent") | phrase from the Chukchi text: "а́чһыта нінэ́рріlӄін — убитыхъ оленей кладутъ рядомъ позади" |
| нінэ́рріlӄін | ckt | proposed |  |  | in а́чһыта нінэ́рріlӄін, explained as «убитыхъ оленей кладутъ рядомъ позади шатра» ("the killed reindeer are laid side by side behind the tent") | "нінэ́рріlӄін — убитыхъ оленей кладутъ рядомъ позади / шатра въ ожиданіи" |
| ре́lӄапат | ckt | proposed |  | варево изъ желудочнаго содержимаго |  | "ре́lӄапат — буквально «варево изъ желудочнаго содержимаго»" |
| wѵры́ткынык | ckt | proposed |  |  | a form of wѵры́ткын «кончикъ развѣтвленія» ("tip of a fork"), paired with тыны́ткынык as a tautology | phrase from the Chukchi text: "wѵры́ткынык тыны́ткынык — собственно здѣсь тавтологія" |
| тыны́ткынык | ckt | proposed |  |  | a form of тыны́ткын «кончикъ роговой вѣтви» ("tip of an antler branch"), paired with wѵры́ткынык as a tautology | "тыны́ткынык — собственно здѣсь тавтологія" |
| wѵры́ткын | ckt | proposed |  | кончикъ развѣтвленія |  | the base word of the Chukchi phrase: "такъ какъ wѵры́ткын «кончикъ развѣтвленія»" |
| тыны́ткын | ckt | proposed |  | кончикъ роговой вѣтви |  | "а тыны́ткын «кончикъ роговой / вѣтви»" |
| ры́тын-пе́рет | ckt | proposed | тынпе́рет |  |  | the full form behind a word of the Chukchi text: "тынпе́рет сокращено изъ ры́тын-пе́рет «схваченное съ / роговъ»" |
| тырђы́туlӄӓј | ckt | proposed |  | кусочекъ мяса |  | lemma from the Chukchi text: "тырђы́туlӄӓј «кусочекъ мяса»" |
| ты́рђытыр | ckt | proposed |  | мясная мякоть, отрѣзанная отъ кости |  | "«мясная мякоть, / отрѣзанная отъ кости»", commentary on a Chukchi text |
| тэкі́чһын | ckt | proposed |  | вообще мясо |  | "тэкі́чһын вообще мясо", a word explained in the notes on a Chukchi text |
| ӄӓӈу́р | ckt | proposed |  |  | in ӄӓӈу́р мӈі́кін «какъ во время обряда мӈік» ("as at the мӈік rite") | "какъ во время обряда", commentary on a Chukchi text; gloss of the phrase “какъ во время обряда мӈік” |
| еlөткө́урђын | ckt | proposed |  | обрядоваго шаманства | "ritual shamanizing", with the men beating the drum and the women dancing | "вождается шаманствомъ" in the note on the Chukchi rite; "ваго шаманства еlөткө́урђын мужчины стучатъ въ бубенъ" |
| енатчы́ырђын | ckt | proposed | Енатчы́ырђын |  |  | "во многихъ подробностяхъ совпадаетъ съ", the rite described in the Chukchi text "описываемымъ въ предлагаемомъ текстѣ" |
| ӄу́тті | ckt | proposed |  |  | in ӄу́тті ветча́ркыт ѵм «другіе же стоятъ» ("while others stand") | "другіе же стоятъ", words of the Chukchi text commented; gloss of the phrase “другіе же стоятъ” |
| ветча́ркыт | ckt | proposed |  |  | a word of a Chukchi phrase glossed "the others stand", of the women at a hunting rite | "другіе же стоятъ", words of the Chukchi text commented; gloss of the phrase “другіе же стоятъ” |
| пөттөре́ырђын | ckt | proposed |  | пляска | "dance"; the slow dance the women perform, facing the drumming men, during ritual shamanism | "пляска эта называется пөттөре́ырђын", the dance of the Chukchi rite |
| ветча́lыт | ckt | proposed |  | стоящія |  | "щины называются просто ветча́lыт «стоящія»", the women at the Chukchi rite |
| а̂тту́уðэ̂н | ckt | proposed |  |  | in the Chukchi name of a kind of chant, glossed "the chant of the ancestors" | "напѣвъ предковъ", followed by "Чукотскіе напѣвы, обрядовые и иные"; gloss of the phrase “напѣвъ предковъ” |
| ђрэ́п | ckt | proposed |  | напѣвъ безъ словъ |  | "напѣвъ безъ словъ, большей частью обрядоваго характера", a word of the Chukchi texts |
| Еlөткө́урђын | ckt | proposed |  | обрядоваго шаманства | "ritual shamanism"; the men beat the drum and the women dance, with various chants | "ваго шаманства еlөткө́урђын мужчины стучатъ въ бубенъ", followed by "Чукотскіе напѣвы, обрядовые и иные" |
| ђрэ́пыт | ckt | proposed |  | Пѣсни | "songs", the heading of a set of women's songs; the plural of the word for a chant, each shaman having his own | "Чукчи чувствительны къ красотѣ такихъ ђрэ́пыт" |
| ӄора́ыркеркын | ckt | proposed |  | сложныя дѣйствія, которыя необходимы для поимки упряжныхъ оленей | "complex actions needed to catch draught reindeer"; a verb | "сложныя дѣйствія, которыя необходимы для поимки упряжныхъ оленей", a verb explained in the notes to a Chukchi text |
| еlђаатко́уlђын | ckt | proposed |  | загонъ изъ саней | "a pen made of sledges", built to catch draught reindeer | "частью для этого требуется построить загонъ изъ саней", notes to a Chukchi text |
| ӈеlђы́lђын | ckt | proposed |  | тонкій и крѣпкій ремень, выкроенный изъ сырой оленьей или тюленьей шкуры | "a thin, strong thong cut from raw reindeer or seal hide" | "тонкій и крѣпкій ремень, выкроенный изъ сырой", notes to a Chukchi text |
| енанкаwа́уркын | ckt | proposed |  | заставлять трещать (огонь) |  | "буквально «заставлять трещать (огонь)»", notes to a Chukchi text |
| ко́онмыlђын | ckt | proposed |  | мясистая часть, къ которой прикрѣплено основаніе языка | "the fleshy part to which the root of the tongue is attached" | "мясистая часть, къ которой прикрѣплено / основаніе языка", notes to a Chukchi text |
| э́ўр-рэ́мкын | ckt | proposed |  | главный человѣкъ |  | "буквально «главный человѣкъ»", a name given to the dead in the notes to a Chukchi text |
| пэнэ́эlын | ckt | proposed |  | покойникъ |  | "слишкомъ часто упоминать слово пэнэ́эlын «покойникъ»" |
| а̂́ттымыт | ckt | proposed |  |  | a word of a Chukchi sentence glossed "they take out the bones and burn them all on the hearth" | "«кости извлекаютъ и на очагѣ сожигаютъ всѣ». Чукчи вообще тщательно сожигаютъ" |
| ђэ́ђтыlінэт | ckt | proposed |  |  | a word of a Chukchi sentence glossed "they take out the bones and burn them all on the hearth" | "«кости извлекаютъ и на очагѣ сожигаютъ всѣ». Чукчи вообще тщательно сожигаютъ" |
| пенјо́lђык | ckt | proposed |  |  | a word of a Chukchi sentence glossed "they take out the bones and burn them all on the hearth" | "«кости извлекаютъ и на очагѣ сожигаютъ всѣ». Чукчи вообще тщательно сожигаютъ" |
| нэнlуwэ́тӄінэт | ckt | proposed |  |  | a word of a Chukchi sentence glossed "they take out the bones and burn them all on the hearth" | "«кости извлекаютъ и на очагѣ сожигаютъ всѣ». Чукчи вообще тщательно сожигаютъ" |
| ђы́ннеђ-ӈытты́ырђын | ckt | proposed |  | промыселъ дичи | "hunting of game"; from the title of a tale, "My hunting of game" | "Мой промыселъ дичи", the title of a Chukchi text "Записано на р. Молондѣ отъ чукчи" |
| Атка̀-Ваа́lірђын | ckt | proposed |  | Хромому Ваалиргыну | "Lame Vaalirgyn" (dative); a man's name: a Chukchi teller who had no herd and lived by hunting | "разсказъ принадлежитъ чукчѣ Атка̀-Ваа́lірђын", a Chukchi man's name |
| Э́јђэlі | ckt | proposed |  |  | a man's name: a Chukchi called the "Chukchi king", a relative of the teller Lame Vaalirgyn, with many wives | "«чукотскій король» Э́јђэlі", a Chukchi man's name |
| у́ттыр | ckt | proposed |  | деревянный лукъ |  | "Въ частности у́ттыр «дере- / вянный лукъ»", notes to a Chukchi text |
| lі́ыр | ckt | proposed |  | настоящій лукъ |  | "«настоящій лукъ» употребляется для обозначенія", notes to a Chukchi text |
| рытва́тыр | ckt | proposed |  | устанавливаемое стрѣляющее орудіе |  | "«огнивный лукъ» т. е. ружье; рытва́тыр «устанавливаемое", notes to a Chukchi text |
| рытку́чын | ckt | proposed |  | соскакивающій лукъ |  | "«соскакивающій лукъ» т. е. самострѣлъ", notes to a Chukchi text |
| эwкэ́wӓ | ckt | proposed |  |  | a word of a Chukchi sentence glossed "the left reindeer struck with its forefoot" | "Чукчи пріучаютъ упряжныхъ оленей къ преслѣдованію лисицъ", note on words of the Chukchi text; gloss of the phrase “лѣвый олень передней ногой ударилъ” |
| а̂тто́оl-ђытка́та | ckt | proposed |  |  | a word of a Chukchi sentence glossed "the left reindeer struck with its forefoot" | "«лѣвый олень передней / ногой ударилъ». Чукчи пріучаютъ упряжныхъ оленей" |
| ђэпты́ткуlын | ckt | proposed |  |  | a word of a Chukchi sentence glossed "the left reindeer struck with its forefoot" | "ногой ударилъ». Чукчи пріучаютъ упряжныхъ оленей" |
| ты́нпытым | ckt | proposed |  | роговой набалдашникъ |  | "роговой набалдашникъ чукотскаго посоха" |
| кэӈу́ӈэ | ckt | proposed |  | чукотскаго посоха | "of the Chukchi staff"; the staff that carries a horn knob | "набалдашникъ чукотскаго посоха кэӈу́ӈэ" |
| кэ́јӈыт | ckt | proposed |  |  | a word of a Chukchi sentence glossed "I visited bears in their dwelling", of hunting a bear in its den | "«медвѣдей я въ жилищѣ по- / сѣтилъ»", words of the Chukchi text commented |
| јара́чыку | ckt | proposed |  |  | a word of a Chukchi sentence glossed "I visited bears in their dwelling", of hunting a bear in its den | "«медвѣдей я въ жилищѣ по- / сѣтилъ»", words of the Chukchi text commented |
| тыјона́тынат | ckt | proposed |  |  | a word of a Chukchi sentence glossed "I visited bears in their dwelling", of hunting a bear in its den | "«медвѣдей я въ жилищѣ по- / сѣтилъ»", words of the Chukchi text commented; gloss of the phrase “медвѣдей я въ жилищѣ посѣтилъ” |
| ка́јӈы-ро̀н | ckt | proposed |  | медвѣжья берлога | "a bear's den" | "собственно медвѣжья берлога", notes to a Chukchi text |
| утку́чын | ckt | proposed |  | соскакивающая ловушка, капканъ |  | "«со- / скакивающая ловушка, капканъ». У чукочъ имѣются въ употребленіи" |
| мэ̀јӈ-ӓ̂́тwэт | ckt | proposed |  | большая лодка |  | "«большая лодка» означаетъ обыкновенную лодку", notes to a Chukchi text |
| ја́нр̌а-а̂́тwуӄај | ckt | proposed |  | челноку | "small boat, canoe" (dative); set against the "big boat", an ordinary boat for two or three people | "противоположность челноку ја́нр̌а-а̂́тwуӄај", notes to a Chukchi text |
| јанр̌а̂́тwуӄај | ckt | proposed | ја́нр̌а-а̂́тwуӄај |  |  | "противоположность челноку ја́нр̌а-а̂́тwуӄај, јанр̌а̂́тwуӄај", notes to a Chukchi text |
| і́рыркын | ckt | proposed |  | толкнуться обо что |  | "«толкнуться обо что»", verb of a Chukchi text explained; "подобнымъ вышеописанному. / Нечего прибавлять, что у чукочъ" |
| і̂́рыркын | ckt | proposed |  | перебрести на другой берегъ рѣки, перейти на другую сторону | "to ford to the other bank of a river, to cross to the other side"; a verb | "брести на другой берегъ рѣки, перейти на другую сторону", verb explained in notes to a Chukchi text |
| аа́ӈкы | ckt | proposed |  | настежь; зіяя; открыто |  | "«настежь; зіяя; открыто»", notes to a Chukchi text |
| Ѐђ-ӈытты́ырђын | ckt | proposed |  | Волчій промыселъ | "wolf hunting"; the title of a tale | "Волчій промыселъ", the title of a Chukchi text "отъ чукчи Нува́т’а" |
| Нува́т | ckt | proposed |  |  | a man's name: a Chukchi teller, recorded on the headwaters of the Kamennaya river | "на верховьяхъ р. Каменной отъ чукчи Нува́т’а", the Chukchi teller's name |
| та́lатаl | ckt | proposed |  | кости, размельченныя молотомъ и вываренныя для добыванія жира | "bones crushed with a hammer and boiled to get fat" | "кости, размельченныя молотомъ и вываренныя для до- / быванія жира", notes to a Chukchi text |
| тот-тө́мыкен | ckt | proposed |  | временъ начала творенія | "of the times of the beginning of creation"; an epithet used to mark something as very ancient | "«временъ начала творенія грудь»", "Странное опредѣленіе тот-тө́мыкен и аналогичныя ему", notes to a Chukchi text |
| lоlо́lђычһын | ckt | proposed |  | грудь | "breast"; in an expression glossed "breast of the times of the beginning of creation" | "«временъ начала творенія грудь»", words of the Chukchi text commented; gloss of the phrase “временъ начала творенія грудь” |
| тот-тө́мӈынӄа́ткен | ckt | proposed |  |  | an epithet akin to the one for "of the beginning of creation", used to mark great antiquity | "Странное опредѣленіе тот-тө́мыкен и аналогичныя ему тот-тө́мӈынӄа́ткен", notes to a Chukchi text |
| тенантө́мӈынкен | ckt | proposed |  |  | an epithet akin to the one for "of the beginning of creation", used to mark great antiquity | "употребляются всегда для указанія большой древности", notes to a Chukchi text |
| lоlо́lђын | ckt | proposed |  | вымя, женская грудь |  | "вымя, женская грудь", notes to a Chukchi text |
| этэчэ́lђӓӄӓј | ckt | proposed |  |  | a word whose meaning the author could not learn; the teller and those around him called it an ancient word from the beginning of creation | "значеніе этого слова я не могъ узнать; разсказ- / чикъ и окружавшіе его люди", a word in a Chukchi teller's text |
| і́lђыlкӓн | ckt | proposed |  | бѣлое мѣсто, бѣлокъ |  | "«бѣлое мѣсто, бѣлокъ» въ отличіе отъ «тундры»", notes to a Chukchi text |
| єłӓк | ckt | proposed |  | тундры | "tundra" (genitive) | "въ отличіе отъ «тундры» єłӓк", notes to a Chukchi text |
| і́lђыlӄӓн | ckt | proposed |  | бѣлое мѣсто, бѣлокъ | "a white place, snowfield"; ground beyond the tree line, under snow nine months of twelve, such as bare hilltops | "Такимъ образомъ безлѣсныя вершины сопокъ", notes to a Chukchi text |
| є́łӓк | ckt | proposed | єłӓк |  |  | "безлѣсныя вершины сопокъ — і́lђыlӄӓн, / но не є́łӓк", notes to a Chukchi text |
| Ме́мlы-ӈытты́ырђын | ckt | proposed |  | Промыселъ тюленя | "seal hunting"; the title of a tale | "Промыселъ тюленя", title of a Chukchi text "Записано въ Анюйской крѣпости отъ чукчи" |
| ача́јпына | ckt | proposed |  | зубокъ | "small tooth, point"; a part of the seal-hunting throwing spear | "Деревянное древко по имени" in the list with "стрѣлка — вэ́мык", translation of a Chukchi text "отъ чукчи Ђа́ðє" |
| вэ́мык | ckt | proposed |  | стрѣлка | "small arrow, head"; a part of the seal-hunting throwing spear | "стрѣлка — вэ́мык. Какъ тюлень, движется человѣкъ", translation of a Chukchi text |
| у́јӈӓ | ckt | proposed |  |  | a word of Chukchi phrases glossed "it became snowless on the sea" and "came to nothing" | "«безъ снѣга на морѣ стало», т. е.", words of the Chukchi text commented |
| ӓ̀łэ́lӄӓ | ckt | proposed |  |  | a word of a Chukchi sentence glossed "it became snowless on the sea", that is, spring | "«безъ снѣга на морѣ стало», т. е.", words of the Chukchi text commented |
| а́ӈӄак | ckt | proposed |  |  | a word of a Chukchi sentence glossed "it became snowless on the sea", that is, spring | "«безъ снѣга на морѣ стало», т. е.", words of the Chukchi text commented |
| ђэнэ́ðін | ckt | proposed |  |  | a word of a Chukchi sentence glossed "it became snowless on the sea", that is, spring | "«безъ снѣга на морѣ стало», т. е.", words of the Chukchi text commented; gloss of the phrase “безъ снѣга на морѣ стало” |
| і́lђы-нэlђы́туlӄӓј | ckt | proposed |  |  | a word of a Chukchi sentence glossed "they make a scrap of white skin in place of a cap", of the seal hunter | "«лоскутокъ бѣлой шкуры / дѣлаютъ вмѣсто шапки»", words of the Chukchi text commented |
| кэlі́ну | ckt | proposed |  |  | a word of a Chukchi sentence glossed "they make a scrap of white skin in place of a cap", of the seal hunter | "«лоскутокъ бѣлой шкуры / дѣлаютъ вмѣсто шапки»", words of the Chukchi text commented |
| нінэтэ́јкӓӄін | ckt | proposed |  |  | a word of a Chukchi sentence glossed "they make a scrap of white skin in place of a cap", of the seal hunter | "«лоскутокъ бѣлой шкуры / дѣлаютъ вмѣсто шапки»", words of the Chukchi text commented |
| ва́ыркар | ckt | proposed |  | маховая сажень |  | "есть единственная мѣра протя- / женія, извѣстная чукчамъ" |
| ва́нкат | ckt | proposed |  | зубъ, по преимуществу моржовый |  | "«зубъ, по преимуществу моржовый»", notes to a Chukchi text |
| ӄа́ӈе-ја́ђыlђын | ckt | proposed |  | кривая ступня |  | "буквально «кривая ступня»", notes to a Chukchi text |
| рыма́ђтыкен | ckt | proposed |  | дальнѣйшій, далѣе расположенный |  | "«дальнѣйшій, далѣе расположенный». Это слово", notes to a Chukchi text |
| тенте́нђѵну | ckt | proposed |  |  | a word of a Chukchi sentence glossed "a stream runs down over the ice", of spring meltwater | "«по льду сбѣгаетъ потокъ»", words of the Chukchi text commented |
| ныпыlыlэ́тӄін | ckt | proposed |  |  | a word of a Chukchi sentence glossed "a stream runs down over the ice", of spring meltwater | "«по льду сбѣгаетъ потокъ»", words of the Chukchi text commented |
| вэ́эм | ckt | proposed |  |  | a word of the tale's phrase "a stream runs down over the ice": meltwater on the spring sea ice | "«по льду сбѣгаетъ потокъ»", words of the Chukchi text commented |
| Ја́јваlӄај-lѵ́мӈыl | ckt | proposed |  | Сказка о сироткѣ | "The tale of the little orphan"; title of a Chukchee tale | "Сказка о сироткѣ", title of a tale among the Chukchi texts, "Чукотскіе тексты съ переводомъ" being the chapter heading; "Ја́јваlӄај-lѵ́мӈыl. Сказка о сироткѣ" |
| Ӈэ́ўс̧ӄӓт | ckt | proposed |  |  | a woman's name: a Chukchee on the Molonda from whom tales were written down | "Записано отъ чукчанки Ӈэ́ўс̧ӄӓт", a Chukchi woman's name |
| чһ | ckt | proposed |  |  | not a word: a consonant group which, like рк, women pronounce as a double ц | "рк, чһ произносятся какъ двойное ц", a sound of the women's pronunciation in a Chukchi tale |
| нытва́ӄенат | ckt | proposed |  |  | a word of tale 25 in the women's pronunciation, which never uses contracted forms for full ones | "никогда не употребляются вмѣсто полныхъ. Напр., въ женскомъ произношеніи", the women's form in a Chukchi tale |
| нытва́ӄаат | ckt | proposed | нытва́ӄенат |  |  | "а въ мужскомъ чаще нытва́ӄаат", the men's form in a Chukchi tale |
| wа́ныс̧ӄа-ја́јваlӄај | ckt | proposed |  | чесоточный сиротка |  | "«чесоточный сиротка». Чесотка и разные"; "встрѣчаются у чукочъ" |
| мі́рђын | ckt | proposed |  | дѣдъ |  | "«дѣдъ»; ӈэ̀w-мі́рђын «бабушка»", notes to a Chukchi text |
| ӈэ̀w-мі́рђын | ckt | proposed |  | бабушка |  | "«дѣдъ»; ӈэ̀w-мі́рђын «бабушка»", notes to a Chukchi text |
| апа́јӈын | ckt | proposed |  | дѣдъ |  | "и эпэ́ӄӓј составляютъ «дѣтскія слова»", "Собственно апа́јӈын / и эпэ́ӄӓј" |
| эпэ́ӄӓј | ckt kpy | proposed |  | бабушка |  | "и эпэ́ӄӓј составляютъ «дѣтскія слова»", notes to a Chukchi text; aligned with The Chukchee (as The Chukchee rules epeˊqäi) |
| э́пы | ckt | proposed |  | дѣдъ |  | "формы отъ малоупотребительнаго Sb. э́пы «дѣдъ»", notes to a Chukchi text |
| ӄӓпаакыђна́тје̂ | ckt | proposed |  | попроси отъ ласта |  | "«попроси отъ ласта»", words of the Chukchi text commented |
| па́акыlђын | ckt | proposed |  | икра четвероногаго и человѣка, ласть кита или тюленя | "the calf of a quadruped or of a man, the flipper of a whale or seal" | "вероногаго и человѣка, ласть кита или тюленя", notes to a Chukchi text |
| ја́ӈан | ckt | proposed |  | узкое пространство съ боковъ и сзади полога | "the narrow space at the sides and back of the sleeping-tent"; always dark, used for storage and for sleeping by day | "узкое пространство съ боковъ и сзади полога", notes to a Chukchi text |
| ӄӓркыlа́wке̂ | ckt | proposed |  |  | a word of the tale's phrase "run round the dwelling": running in a circle, a favourite pastime of the young | "«вокругъ жилища бѣгай». Бѣганье", words of the Chukchi text commented |
| му́łымуl | ckt | proposed |  |  | a word of the tale's phrase "face all blood": a crimson-ruddy face, a mark of beauty | "«лицо совсѣмъ кровь». Багрово-румяное", words of the Chukchi text commented |
| пэlу́тэн | ckt | proposed |  | бобръ |  | "составляетъ самый дорогой мѣхъ чукотской / торговли съ русскими" |
| тэӈ-уэ́lы | ckt | proposed |  | чисто черные |  | "«чисто черные». Но въ Колымскомъ округѣ", notes to a Chukchi text |
| кэlі́lын | ckt | proposed |  | пестрый |  | "«пестрый» и кӓ́ӈу «пѣгій»", "У оленныхъ чукочъ" |
| кӓ́ӈу | ckt | proposed |  | пѣгій |  | "«пѣгій», а также смѣшанный", "У оленныхъ чукочъ" |
| ві̂́ткуӓ̂т | ckt | proposed |  |  | a word of the tale's phrase "all died out": a whole village punished by death from hunger | "«вымерли всѣ». Наказаніе голодной смертью", words of the Chukchi text commented |
| мѵкэ́тјі | ckt | proposed |  |  | a word of the tale's phrase "multiplied, became an inhabitant, constantly arranges races", said of the orphan grown rich in reindeer | "«умножился, жителемъ / сталъ, постоянно устраиваетъ бѣга»", words of the Chukchi text commented |
| ны́мныму | ckt | proposed |  |  | a word of the tale's phrase "multiplied, became an inhabitant, constantly arranges races", said of the orphan grown rich in reindeer | "«умножился, жителемъ / сталъ, постоянно устраиваетъ бѣга»", words of the Chukchi text commented |
| нэ́lђі̂ | ckt | proposed |  |  | a word of the tale's phrase "multiplied, became an inhabitant, constantly arranges races", said of the orphan grown rich in reindeer | "жителемъ / сталъ, постоянно устраиваетъ бѣга" in the notes to a Chukchi tale |
| эм-ірэ́lын | ckt | proposed |  |  | a word of the tale's phrase "multiplied, became an inhabitant, constantly arranges races", said of the orphan grown rich in reindeer | "постоянно устраиваетъ бѣга" renders the phrase quoted from the Chukchi tale |
| Іцэ́lыт | ckt | proposed | Ірэ́lыт |  |  | "Записано на р. Острокаменной отъ чукчанки" heads the text of this Chukchi tale, of which this is the title |
| Ірэ́lыт | ckt | proposed |  | хозяева, устроившіе бѣгъ | "the hosts who have arranged the race"; also the title of a tale | "хозяева, устроившіе бѣгъ" explains it in a Chukchi tale's notes; also the title of "Соперники на скачкахъ" |
| ђыто́-каlе́lы | ckt | proposed |  | крупная гусеница … пестробокъ | "a large caterpillar", called pestrobok ("motley-sides") by the Russians | "что вполнѣ соотвѣтствуетъ чукотскому названію" |
| каlче́lђын | ckt | proposed |  | маленькій бурый жучекъ съ бѣлой головкой |  | "маленькій бурый / жучекъ съ бѣлой головкой" in the notes on the Chukchi tale's creatures, beside "чукотскому названію" |
| Ко́рђыlђы-ӈа́ўт | ckt | proposed |  |  | what the tales call the ко́рђыlђын, a small spider that flies through the air on gossamer, as a woman | "въ сказкахъ онъ называется женщиной" in the notes to a tale taken down from a Chukchi woman |
| Тӓ́ӄі-нэ́ўт | ckt | proposed |  | Блестящая женщина |  | "играетъ довольно видную роль во многихъ сказкахъ" of the beetle in these Chukchi tales |
| а́таl-тє́чірђын | ckt | proposed |  | сифилисъ | "syphilis", which the beetle-woman of the tales, cursing him, promises to send on her husband's offspring | "обѣщая послать ему сифилисъ" in the Chukchi tale's notes |
| а́таl-та́н̀ӈын | ckt | proposed |  | чуванкой | "a Chuvan woman", what the beetle-woman of the tales is called, in keeping with her curse of syphilis | "отвѣтственно этому она называется чуванкой": the word by which the Chukchi tale calls her a Chuvan woman |
| ја́нр̌а-ӈа́јӄај | ckt | proposed |  |  | a word of the tale's phrase "one must round the rock that stands apart", said jokingly of a big stone round which the race is run | "кругомъ отдѣльно стоящей скалы / нужно обогнуть" is the line of the Chukchi tale this note quotes |
| рыкавра́wђо | ckt | proposed |  |  | a word of the tale's phrase "one must round the rock that stands apart", said jokingly of a big stone round which the race is run | "кругомъ отдѣльно стоящей скалы / нужно обогнуть" |
| Мӈѐ-мца́нlыӈын | ckt | proposed | Мӈѐ-мра́нlыӈын |  |  | "Комаръ съ женой справляли служеніе" opens the tale this titles, "отъ чукчанки" by its record |
| Мӈѐ-мра́нlыӈын | ckt | proposed |  | Справляющій служеніе комаръ | "The mosquito holding a rite"; title of a tale | "Справляющій служеніе комаръ" is the tale this second title heads, taken down "отъ чукчанки" |
| Ђэ́wэ | ckt | proposed |  |  | a cry of the rite held by the mosquito and his wife in a tale, also heard in a Raven tale | "Комаръ съ женой справляли служеніе" in a Chukchi tale; the call of the rite |
| эђэђэ́ј | ckt | proposed |  |  | an exclamation of the rite held by the mosquito and his wife in a tale | "Комаръ съ женой справляли служеніе" in a Chukchi tale; an exclamation |
| мӈе́ырђын | ckt | proposed | Мӈе́ырђын |  |  | "Здѣсь изображается праздникъ" and "Относительно служенія … см. № 21" in notes on Chukchi rites, "у чукочъ" |
| пlэ́кыт | ckt | proposed |  |  | a word of the phrase "turn the boots inside out": the mosquito asks his wife to turn back the boots hung up to dry | "Когда чукча отдыхаетъ / дома" explains the phrase from the Chukchi tale |
| ӄӓнlі́нэт | ckt | proposed |  |  | a word of the phrase "turn the boots inside out": the mosquito asks his wife to turn back the boots hung up to dry | "выверни сапоги" is said in the Chukchi tale; "Когда чукча отдыхаетъ" |
| Ва́lвы-lѵ́мӈыl | ckt | proposed |  | Воронья сказка | "A Raven tale"; title of a Chukchee tale | "Воронья сказка. / На промыселъ пошелъ": the title of a tale among the Chukchi texts |
| ро̂ра́аркын | ckt | proposed |  | собираться вмѣстѣ |  | "собираться вмѣстѣ», — у русскихъ на Колымѣ": the Russian word is given as equivalent of the tale's word |
| ро́ӄыр | ckt | proposed |  | оленій оводъ |  | "Это слово происходитъ отъ" says the tale's word derives from it; "чукотское стадо" |
| пэ́нвэl | ckt | proposed |  | олень одногодокъ … лончакъ | "a one-year-old reindeer", in Kolyma Russian lonchak; from the start of winter to two years of age | "Степени оленьяго возраста, различаемыя чукчами" |
| ӄа́јӯ | ckt | proposed |  | теленокъ |  | "Степени оленьяго возраста, различаемыя чукчами, таковы" |
| пе́ечвак | ckt | proposed |  | пыжикъ; комлякъ |  | "различаемыя чукчами, таковы"; heads the age from midsummer to winter's end |
| крымы́шты | ckt | proposed |  | третякъ |  | "Отъ двухлѣтняго до трехлѣтняго возраста" in the list "различаемыя чукчами" |
| таачымы́нты | ckt | proposed |  | четвертакъ |  | "Отъ трехлѣтняго до четырехлѣтняго возраста" in the list "различаемыя чукчами" |
| чѵ́мӈы | ckt | proposed |  | быкъ |  | "Отъ четырехлѣтняго возраста и выше" in the list "различаемыя чукчами" |
| кы́ры̆ӈы | ckt | proposed |  | матерой быкъ |  | "Отъ четырехлѣтняго возраста и выше" in the list "различаемыя чукчами" |
| ђы̀тһ-е́тын | ckt | proposed |  | озерный хозяинъ |  | "озерный хозяинъ», имѣющій ребенка" quoted from the Chukchi tale; the note calls the idea, not the word, Yukaghir |
| ті́нтінык | ckt | proposed |  |  | a word of the tale's phrase "began to fish on the ice" | "на льду сталъ удить" is the phrase of the Chukchi tale |
| а̂неlө́е̂ | ckt | proposed |  |  | a word of the tale's phrase "began to fish on the ice" | "на льду сталъ удить" |
| єннэ́н | ckt | proposed |  | рыба |  | "имѣютъ долгую гласную вмѣсто / двойной" of the Chukchi noun |
| јӓӄа́к | ckt | proposed |  | носъ |  | "имѣютъ долгую гласную вмѣсто / двойной" of the Chukchi noun |
| єнне-єн | ckt | proposed | єннэ́н |  |  | "основа Sb. удваивается" gives this as the doubled form of the Chukchi noun |
| јӓӄа-(ј)ак | ckt | proposed | јӓӄа́к |  |  | "основа Sb. удваивается" gives this as a form of the Chukchi noun |
| јӓӄа́ак | ckt | proposed | јӓӄа́к |  |  | "слово произносится впрочемъ также и": a variant pronunciation of the Chukchi noun |
| Ва́теля | ckt | proposed |  |  | a man's name: a Chukchee from whom a tale and incantations were written down at Akonaike | "отъ чукчи Ва́теля" |
| тот-томwа́ткен | ckt | proposed |  | происходящими отъ начала творенія |  | "эти разсказы названы тот-томwа́ткен", the title of Chukchi tales "отъ чукчи" |
| че́lђу-пыlвы́нтын | ckt | proposed |  | красное желѣзо |  | "совершенно чукотскаго характера" and "Золота чукчи не знаютъ" frame this note on metal words |
| че́ðо-пыlвы́нтын | ckt | proposed |  | красное желѣзо |  | "буквально «красное желѣзо», т. е. красная / мѣдь": variant form in the note ending "Золота чукчи не знаютъ" |
| ванѐ-пыlвы́нтын | ckt | proposed |  | Желтая мѣдь или латунь … желѣзо, употребляемое для колокольчиковъ | "yellow copper or brass", that is, "iron used for little bells" | "Желтая мѣдь или латунь" is so named, in the note ending "Золота чукчи не знаютъ" |
| вэні́вэн̀ | ckt | proposed |  | колокольчикъ |  | "для колокольчиковъ" is followed by this word for the bell; "Золота чукчи не знаютъ" |
| е́тчы-пыlвы́нтын | ckt | proposed |  | дорогое желѣзо |  | "дорогое желѣзо». Золота чукчи не знаютъ" |
| е́wlы-кы́ттыðан | ckt | proposed |  | длиннокосая |  | "Длинныя густыя косы и" explains the epithet from the Chukchi tale |
| мѵ́ђ-ныму | ckt | proposed |  |  | a word of the tale's phrase "became with many dwellings", i.e. turned into a tribe | "стали со многими жительствами" is the phrase of the Chukchi tale |
| нэ́lђӓ̂т | ckt | proposed |  |  | a word of the tale's phrase "became with many dwellings", i.e. turned into a tribe | "стали со многими жительствами", т. е. "превратились въ племя" |
| ӄlэ́ј | ckt | proposed |  |  | a form of address from the obsolete noun ӄlі́к, "man, male", which survives only in this form and in derivatives | "форма обращенія отъ устарѣлаго" says the note on the Chukchi tale's word |
| ӄlі́к | ckt | proposed |  | человѣкъ, самецъ |  | "которое сохранилось только въ этой формѣ": the obsolete stem of the Chukchi address |
| ӄlі́кін | ckt | proposed |  | новорожденный бычокъ |  | "также въ производныхъ" from the obsolete Chukchi stem |
| ӄlі́ккін | ckt | proposed |  | двадцать |  | "отъ одного человѣка" explains this derivative of the same Chukchi stem |
| мѵђ-ӈэ́wӓнlыӄӓlті | ckt | proposed |  |  | a word of the tale's phrase "to thee many appointed as wives" | "тебѣ много назначенныхъ въ жены" is the Chukchi tale's phrase, discussed "среди чукочъ" |
| Мэwэ́тірђын | ckt | proposed |  |  | a man's name: a Chukchee known to the author who had seven wives | "Изъ извѣстныхъ мнѣ случаевъ чукча" |
| Рэ́мкыlын | ckt | proposed |  |  | a man's name: a Chukchee on the Molonda, Omolon and Oloi from whom tales and incantations were written down | "отъ чукчи Рэ́мкыlын’а"; "Разсказано чукчей Рэ́мкыlын’омъ на р. Омолонѣ." |
| ныпі́ркыӄін | ckt | proposed |  |  | a rhyming word of a tale, noted in the commentary only as a sound-play | "тоже созвучія / (сравнить № 12, прим. 6)" in the notes to a Chukchi tale |
| ныперкыјо́ӄен | ckt | proposed |  |  | a rhyming word of a tale, noted in the commentary only as a sound-play | "тоже созвучія (сравнить № 12, прим. 6)" of the Chukchi text's rhyming words |
| ру́нін | ckt | proposed |  |  | a rhyming word of a tale, noted in the commentary only as a sound-play | "тоже созвучія / (сравнить № 12" names this among the sound-plays of the Chukchi text |
| ку́ннін | ckt | proposed |  |  | a rhyming word of a tale, noted in the commentary only as a sound-play | "тоже созвучія / (сравнить № 12" covers it, in the notes to a Chukchi tale |
| Төјка̀-lѵ́мӈыl | ckt | proposed |  | Сказка о (рыбѣ) Туйкетуй | "Tale of the (fish) Tuiketui"; the title of a Chukchi tale | "Сказка о (рыбѣ) Туйкетуй" is what this title heads, recorded "отъ чукчи" |
| Эlу́кы | ckt | proposed |  |  | the name of a lake at the very head of the Birch River (the Great Anyui), where a giant fish lived in a tale | "На верховьѣ Березовой рѣки, на самомъ верховьѣ, озеро есть": the lake's name in a Chukchi tale |
| Wы́lђыl-ва́ам | ckt | proposed |  | Березовая рѣка |  | "Такъ называютъ чукчи рѣку / Большой Анюй" |
| јууткуннэ́н | ckt | proposed |  | щука |  | "Но чукотскій / разсказъ все-таки отличаетъ эту баснословную рыбу отъ щуки" |
| Кэlі́lђу | ckt | proposed |  |  | a huge man-eating beast of a Chukchi tale, living in the Anyui mountains; a footnote asks whether it is a wolf | "разсказъ о Кэlі́lђу", cited after "чукотскій / разсказъ" about the pike; the name in a Chukchi tale |
| міӈ̀кэ́міl | ckt | proposed |  |  | in the question translated "in what condition is your calm?", a polite greeting on meeting that concerns the herd's safety from wolves | "въ какомъ положеніи твое / спокойствіе?" quoted from a Chukchi incantation |
| lымкы́ырђын | ckt | proposed |  |  | in the question translated "in what condition is your calm?", a polite greeting on meeting that concerns the herd's safety from wolves | "въ какомъ положеніи твое / спокойствіе?" |
| ђыны́wміч | ckt | proposed |  | соотвѣтственное тебѣ |  | "употребляется для / выраженія подчиненія" in notes on a Chukchi incantation |
| Енанмаlа̀w-е́wђан | ckt | proposed |  | Лечебный заговоръ | "a healing charm"; the heading of several Chukchi charms | "Лечебный заговоръ. / Наружу немного подальше пошелъ я": the title over a Chukchi incantation |
| Ра́ўчһа-женщина | ckt | proposed |  |  | the name of the charms' old woman Ра́ўчһа-ӈа́ўт, its second half ("woman") put into Russian (1-188) | "Куча-женщина имя. Сосѣдка же, главная жительница": a spirit's name in a Chukchi incantation, the second half Russian |
| ва́єӈӄач | ckt | proposed |  | нахожденіе ближе чего нибудь | "being nearer than something"; used in a healing charm | "означаетъ нахожденіе ближе чего нибудь" in a note on a Chukchi incantation |
| јє́јекык | ckt | proposed |  |  | in the charm phrase translated "on this side, as it were, further than the sky" | "по эту сторону какъ-бы / неба дальше" is the incantation's phrase; "всѣхъ чукотскихъ заговоровъ" |
| јє́јекыђ | ckt | proposed |  |  | in the phrase јє́јекыђ рыма́ђты, the usual term for the realm of charms and shamanic searching, beyond the bounds of our universe | "есть обыкновенный терминъ для обозначенія / области заклинаній и шаманскаго исканія", "у чукочъ" |
| Ку́чӓ-ӈэ́ўт | ckt | proposed |  |  | one of two little old women who appear in the charms; such very decrepit old women hold all kinds of magic | "старушки вообще являются у чукочъ владѣлицами" |
| Ра́ўчһа-ӈа́ўт | ckt | proposed |  |  | one of two little old women who appear in the charms, called to for help with the sick; such old women hold all kinds of magic | "о двухъ старушкахъ заговоровъ" names it; such old women are "у чукочъ владѣлицами" |
| Ра́ўчһа | ckt | proposed |  |  | the first part of the name Ра́ўчһа ӈа́wӄај, one of two little old women of the charms | "Маленькія очень дряхлыя старушки вообще являются у чукочъ" |
| ӈа́wӄај | ckt | proposed |  |  | the second part of the name Ра́ўчһа ӈа́wӄај, one of two little old women of the charms | "старушки вообще являются у чукочъ владѣлицами / всякихъ волшебствъ" follows this name |
| Ра́ўчһа-ӈа́wӄај | ckt | proposed |  |  | an old woman of the charms, chiefly a good sorceress, set against the evil old woman with spells of some tales | "по преимуществу добрая волшебница" in tales the note places "у чукочъ" |
| е́wђан-ынпыӈа́wӄај | ckt | proposed |  | старушка съ заговорами |  | "старушка съ заговорами", "по преимуществу добрая волшебница" |
| ӈа́ўl | ckt | proposed |  | спеціальное слово обращенія между женщинами | "a special word of address between women" | "спеціальное слово обращенія между женщинами" in a note on a Chukchi incantation |
| є́рђін | ckt | proposed |  |  | in the charm phrase translated "their thongs, as it were" | "ихъ ремни какъ будто" is the Chukchi incantation's phrase, on thongs "для оленныхъ чукочъ" |
| ӈє́lђычһын | ckt | proposed |  |  | in the charm phrase translated "their thongs, as it were"; thongs are a prominent part of the gifts made to a shaman | "ихъ ремни какъ будто"; "вообще для оленныхъ чукочъ они имѣютъ не малую цѣнность" |
| у́мкы | ckt | proposed |  | бѣлый медвѣдь |  | "Всѣ описанныя дѣйствія исполняются человѣкомъ" in a note on the Chukchi incantation |
| кэ́јӈын | ckt | proposed |  | бурый медвѣдь |  | "отъ старости / впрочемъ тоже побѣлѣвшій" in a note on the Chukchi incantation |
| Ајӈанва́т | ckt | proposed | Ајӈан̀ва́т |  |  | "Записано отъ чукчи Ајӈанва́т’а" |
| Карпа́јӈын | ckt | proposed |  |  | a bird with iron flight feathers and iron paws, found only in charms | "встрѣчается только въ заговорахъ": the bird of this Chukchi incantation; possible Russian borrowing is said of the charm |
| Е́wђан | ckt | proposed | е́wђан |  |  | "Записано отъ чукчи Ва́теля на урочищѣ Акона́йке" precedes the incantation so titled; also listed in a later tale's notes |
| Ӓму́lін | ckt | proposed |  |  | a man's name: a Chukchee from whom the author wrote down a charm and a tale | "Записано отъ чукчи Ӓму́lін’а" |
| Ја́нөт-lа́ўт | ckt | proposed |  | Передняя голова |  | "Объ эти звѣзды считаются братьями" in the notes to a Chukchi incantation |
| Ја́аl-lа́ўт | ckt | proposed |  | Задняя голова |  | "звѣзда Вега. Объ эти звѣзды считаются братьями" |
| Ђы́тһыlын | ckt | proposed |  |  | in the phrase translated "sunset and sunrise (are) in exchange marriage", said of a related pair in the sky | "Существуютъ еще другія небесныя родственныя / пары" in notes on the Chukchi incantation |
| ђэӈэwту́мђӓ | ckt | proposed |  | въ перемѣнномъ бракѣ | "in exchange marriage"; said of related pairs in nature, and in the title of the tale of the Raven and the Eagle | "въ перемѣнномъ бракѣ", in Chukchi incantation notes and as title of a tale |
| Ӄера́lђын | ckt | proposed |  |  | in the phrase translated "the west wind with the east, (husband) with wife", said of a related pair in nature | "западный / вѣтеръ съ восточнымъ (мужъ) съ женой" |
| эӈэнэ́ӈэ | ckt kpy | proposed | эӈэ́нэӈэ |  |  | "вѣтеръ съ восточнымъ (мужъ) съ женой" glosses the pair this belongs to; aligned with The Chukchee (as The Chukchee rules eñeˊneñe) |
| ђэӈэ́wӓнӓ | ckt | proposed |  |  | in the phrase translated "the west wind with the east, (husband) with wife", said of a related pair in nature | "западный / вѣтеръ съ восточнымъ" |
| Кэ́јміткін | ckt | proposed | кэ́јміткін |  |  | "Охраняющій младенцевъ заговоръ" is headed by this title, "отъ чукчи" |
| Кајме́тірђын | ckt | proposed |  | особый видъ заговоровъ, охраняющихъ младенцевъ | "a special kind of charms that protect infants" | "есть особый видъ заговоровъ, охраняющихъ мла- / денцевъ. Чукчи очень дѣтолюбивы" |
| А́н̀ӈена-е́wђан | ckt | proposed |  | Заговоръ гнѣва | "a charm of anger"; the heading of a Chukchi charm that does harm | "Приморскую дальнюю вѣсть кажется слышалъ я" opens the Chukchi incantation this titles |
| ве̂l-ора́wеðа-тырђы́туlӄӓј | ckt | proposed |  |  | in the phrase translated "cuts off a piece of flesh from a dead man", from a harmful charm | "у мертваго человѣка / кусокъ мяса отрѣзываетъ" quoted from the Chukchi incantation |
| нінэ́чвіӄін | ckt | proposed |  |  | in the phrase translated "cuts off a piece of flesh from a dead man", from a harmful charm | "кусокъ мяса отрѣзываетъ" |
| ві́н̀вє | ckt | proposed |  |  | in the phrase translated "they secretly take the urine", from a harmful charm | "тайно берутъ мочу" is the phrase of the Chukchi incantation quoted here |
| нінэпі́ріӄін | ckt | proposed |  |  | in the phrase translated "they secretly take the urine", from a harmful charm | "ві́н̀вє нінэпі́ріӄін а́чан «тайно берутъ мочу»" in the note to incantation № 40, "Записано отъ чукчи Ајӈанва́т’а" |
| а́чан | ckt | proposed |  |  | in the phrase translated "they secretly take the urine", from a harmful charm | "нінэпі́ріӄін а́чан «тайно берутъ мочу»"; word of the Chukchi incantation's phrase |
| Ојва́чырђ-е́wђан | ckt | proposed |  | Заговоръ для порчи | "a charm for doing harm"; the heading of a Chukchi charm | heading of incantation № 41, "Записано отъ чукчи Рэ́мкыlын’а на р. Молондѣ." |
| Каӈера́lђын | ckt | proposed | каӈера́lђын |  |  | "Каӈера́lђын привожу: «Постоянно царапай его и пробей." in a Chukchi incantation |
| тэну́јђын | ckt | proposed |  | тюленья шкура |  | "тэну́јђын — тюленья шкура, большей частью содранная въ видѣ" |
| јэ́н | ckt | proposed |  |  | in the phrase јэ́н еђы́нтока, translated "even before the coming of the cool season", from a harmful charm | "јэ́н еђы́нтока «еще до наступленія прохладнаго времени»" explaining the incantation's text |
| еђы́нтока | ckt | proposed |  |  | in the phrase јэ́н еђы́нтока, translated "even before the coming of the cool season", from a harmful charm | "еђы́нтока «еще до наступленія прохладнаго времени»" in the note to the Chukchi incantation |
| Ра́чвуӈк-е́wђан | ckt | proposed |  | Состязательный заговоръ | "a contest charm"; the heading of a Chukchi charm | heading of incantation № 42, "Записано отъ чукчи Рэ́мкыlын’а на р. Молондѣ." |
| ко́рђыlђы-ӈа́ўт | ckt | proposed | Ко́рђыlђы-ӈа́ўт |  |  | "то-же что ко́рђыlђы-ӈа́ўт, — сказочное названіе" |
| ратһыłо́а̂ | ckt | proposed |  | вспотѣетъ |  | "ратһыłо́а̂ «вспотѣетъ». Чукчи вообще легко потѣютъ" |
| ђыłо̀-ра́мкын | ckt | proposed |  | потѣющій народъ |  | "называютъ сами себя между прочимъ ђыłо̀-ра́мкын «потѣющій народъ»" |
| Чіђэ̀ј-вэ́эм | ckt | proposed |  | «песчаная рѣка» … Млечный путь | "sandy river"; the Chukchi name of the Milky Way | "Такъ называютъ чукчи / Млечный путь." |
| Эм-нуӈ-і́ђын | ckt | proposed |  | восточный вѣтеръ |  | "Эм-нуӈ-і́ђын — восточный вѣтеръ, то-же что эӈэ́нэӈэ"; note to a Chukchi incantation |
| эӈэ́нэӈэ | ckt kpy | proposed |  | восточный вѣтеръ | "the east wind" | "восточный вѣтеръ, то-же что эӈэ́нэӈэ"; aligned with The Chukchee (as The Chukchee rules eñeˊneñe) |
| Ва́ырђу-wе́т̀һаw | ckt | proposed |  | «бытовое слово», пословица | "everyday word", a proverb | "Ва́ырђу-wе́т̀һаw буквально «бытовое слово», пословица. Пословицы мало упо- / требительны у чукочъ" |
| Ӄе́wре-је́lы-ра́чвуӈкен | ckt | proposed |  |  | in Ӄе́wre-је́lы-ра́чвуӈкен wе́т̀һаw, the heading over a set of tongue-twisters, which are popular among adolescents | "Ӄе́wре-је́lы-ра́чвуӈкен wе́т̀һаw." heads the tongue-twisters in the Chukchi texts; "Скороговорки (торопливо-язычно-состязательныя слова)." |
| о́броти | ru | proposed |  |  |  | "подъ ремнями оброти стирается шерсть"; Russian word for a halter in the Russian translation and note |
| куӄанне́lкан | ckt | proposed |  | рубецъ отъ о́броти |  | "куӄанне́lкан «рубецъ отъ о́броти»" |
| та-пађты-ӈ-е́чһын | ckt | proposed |  | орудіе для дѣланія саней |  | "та-пађты-ӈ-е́чһын «орудіе для дѣланія саней» — изъ глагольной основы" |
| пађты | ckt | proposed |  | сани |  | "основы существительнаго пађты — сани, употребляемой только слитно" |
| ӈ | ckt | proposed |  |  | a suffix of the active verb, in the analysis of the word for a tool for making sledges | "activi verbi -ӈ и суффикса instrumenti ечһын"; verb suffix in the analysis of a Chukchi tongue-twister word |
| ечһын | ckt | proposed |  |  | the suffix of the instrument, in the analysis of the word for a tool for making sledges | "суффикса instrumenti ечһын. Подъ этимъ орудіемъ подразумѣвается" |
| Ђцэ́пыт | ckt | proposed | Ђрэ́пыт |  |  | song № 46 "Въ женскомъ произношеніи. Въ мужскомъ произношеніи.", taken down "отъ чукчанки Чэ́јвуӈэ" |
| Ђрэ́пыт | ckt | proposed |  | Пѣсни | "Songs"; the heading of a set of songs, in the male pronunciation; women say Ђцэ́пыт | "Ђцэ́пыт. Ђрэ́пыт." the heading of the songs, women's and men's pronunciation, "Записано отъ чукчанки Чэ́јвуӈэ на р. Молондѣ." |
| Чэ́јвуӈэ | ckt | proposed |  |  | a woman's name: a Chukchi woman on the Molonda River from whom the author wrote down songs | "Записано отъ чукчанки Чэ́јвуӈэ на р. Молондѣ." |
| Па́ркаl | ckt | proposed |  |  | a woman's name: a young Chukchee widow on the Molonda whose family died in an epidemic; a song and a tale were taken down from her | "№ 2 принадлежитъ чукчанкѣ Па́ркаl, молодой вдовѣ" |
| Акона́јке | ckt | proposed |  |  | a place name: a locality (урочище) where many of the tales and songs were taken down | "Записано отъ чукчи Айвана на урочищѣ Акона́јке." |
| учвыні́чуркын | ckt | proposed |  | качаться |  | "Въ № 1 учвыні́чуркын «качаться». Чукчанки сопровождаютъ свое пѣніе" |
| пі̀lђ-эјӈэ́ркын | ckt | proposed |  | хрипѣть горломъ |  | "пі̀lђ-эјӈэ́ркын «хрипѣть / горломъ»"; word of the Chukchi women's songs |
| тӓ́ӄі-ӈэ́ўт | ckt | proposed |  | жучья женщина |  | "Въ № 4 тӓ́ӄі-ӈэ́ўт «жучья женщина»" |
| мы́lђымыl | ckt | proposed |  | бугорокъ жертвенной земли, насыпаемый надъ кучкой раздробленныхъ костей и остатковъ ѣды | "a mound of sacrificial earth heaped over a pile of crushed bones and food leavings", made after the chief autumn festival | "мы́lђымыl — / бугорокъ жертвенной земли, насыпаемый надъ кучкой" |
| wѵ́lђы-ӄаанма́тірђын | ckt | proposed |  | убойки неполношерстныхъ (оленей) | "the slaughter of the short-haired (reindeer)"; the chief autumn festival | "убойки неполношерстныхъ (оленей) — / wѵ́lђы-ӄаанма́тірђын."; the autumn festival named in the note to the Chukchi songs |
| Mémoires | none | proposed |  |  |  | French title of a serial in a reference: "Mémoires de l’Académie Impériale des Sciences" |
| St.-Pétersbourg | none | proposed |  |  |  | place name inside the French title "Académie Impériale des Sciences de St.-Pétersbourg" |
| Série | none | proposed |  |  |  | French word of the bibliographic reference "VII-e / Série. Tome III, №10." |
| Кукэ̀ł-і́рын | ckt | proposed |  | одежда изъ американской выхухоли | "a garment of American muskrat", which the Maritime Chukchee bring to the Anyui fair for sale; the Kolyma Russians call them "mouse parkas" | "Кукэ̀ł-і́рын — собственно «одежда изъ американской выхухоли" in the restored Chukchi phrases |
| кукэ́ðӓн | ckt | proposed |  | американской выхухоли | "American muskrat" (printed in the genitive) | "смѣшалъ кукэ́ðӓн съ обыкновенной мышью"; the translator into Chukchi confused the two words |
| піпы́кыlђ-і́рыт | ckt | proposed |  |  | a translator's mistaken rendering of "garment of American muskrat", made by confusing the muskrat with the ordinary mouse (піпы́кыlђын); no such thing exists | "у него вышло pipixilnit irenit (піпы́кыlђ-і́рыт)"; the Chukchi words of the faulty translation |
| Төт-төмwа́ткен | ckt | proposed | Тот-төмwа́ткен |  |  | "Төт-төмwа́ткен пы́ӈыl. О началѣ творенія вѣсть." heading of a Chukchi creation tale |
| Кэ́ӈычвэў | ckt | proposed |  |  | one of the two lands that alone existed at the start of a creation tale: a long high ridge, where the reindeer breeders were made from stone pillars | "Были только двѣ земли, Lу́рэн и Кэ́ӈычвэў." in the Chukchi creation tale |
| пче́каlђын | ckt | proposed |  | каждая маленькая птичка, но по преимуществу трясогузка и говорушка … просто мелкая птичка безъ опредѣленія породы | "any small bird, but chiefly the wagtail and the warbler"; "simply a small bird, species not specified" | "пче́каlђын — каждая маленькая птичка, но по преимуществу трясогузка" |
| сѣ́ндуху | ru | proposed |  |  |  | "у русскихъ / колымчанъ «сѣ́ндуха» или «сѣ́нтуха»"; Kolyma Russian word kept in the translation |
| зиму́шку | ru | proposed |  |  |  | "Lы́е-пче́каl- / ђын — мѣст. русск. нарѣч. «зимушка»" |
| сѣ́ндуха | ru | proposed |  |  |  | "у русскихъ / колымчанъ «сѣ́ндуха» или «сѣ́нтуха»" |
| сѣ́нтуха | ru | proposed |  |  |  | "«сѣ́ндуха» или «сѣ́нтуха». За неимѣніемъ точнаго обще-русскаго вы- / раженія" |
| Каӄӄе́еlын | ckt | proposed |  | Кашляющій | "the coughing one"; the name of the ptarmigan in a creation tale | "Куропатку нашли по дорогѣ. Куропатка Каӄӄе́еlын" |
| нөта́рмын | ckt | proposed |  | землелазъ | "ground-creeper"; a nickname used in tales, here of the зимушка, a small bird | "нөта́рмын — прозвище сказочное." |
| Ма́кы | ckt | proposed |  | клапанъ дѣтской одежды, подвязываемый снизу | "the flap of a child's garment, tied on from below" | "Ма́кы, у русскихъ колымчанъ «ма́ка»"; the native word set against the Russian one, in a Chukchi tale |
| ма́ка | ru | proposed |  |  |  | "у русскихъ колымчанъ «ма́ка» — клапанъ дѣтской одежды" |
| Ва́теl | ckt | proposed |  |  | a man's name: a Chukchee on the Anyui River from whom a creation tale was taken down in 1896 | "Записано отъ чукчи Ва́теl’я на р. Анюѣ въ 1896 г." |
| Кє́lє | ckt | proposed | Кэ́lє |  |  | "Погнались / сзади Кє́lє. Воронъ летитъ и клюетъ"; the spirit in a Chukchi tale |
| өккама́к | ckt kpy | ratified | өкка́мак |  |  | "Два өккама́к’а¹), ставъ людьми, пошли къ справляющему шаманскій"; aligned with The Chukchee (as The Chukchee rules ok-kaˊmak, Koryak); ckt kpy, the editor's ruling 2026-12-23: Koryak, and "The word kaˊmak is used also in Chukchee for the “spirit of disease”" (The Chukchee, 2-038); "Тогда тѣ перестали, / ставъ снова өккама́к’ами." in a tale "Записано отъ чукчи Рэ́мкыlын’а"; aligned with The Chukchee (as The Chukchee rules ok-kaˊmak, Koryak); ckt kpy, the editor's ruling 2026-12-23: Koryak, and "The word kaˊmak is used also in Chukchee for the “spirit of disease”" (The Chukchee, 2-038) |
| Эђэ́ј | ckt | proposed |  |  | an exclamation spoken in reply in the dialogue of the tales | interjection in Chukchi tales: "«Эђэ́ј! Да вѣдь не съумѣешь!» — «Посмотримъ!»" |
| атта́w | ckt | proposed | Атта́w |  |  | "атта́w мөрђына́н — до насъ нѣтъ дѣла" |
| мөрђына́н | ckt | proposed |  |  | the second word of атта́w мөрђына́н, footnoted «до насъ нѣтъ дѣла, не стоитъ заботиться о насъ» ("never mind us, we are not worth troubling about") | "мөрђына́н — до насъ нѣтъ дѣла, не стоитъ заботиться о насъ." |
| та́јӈыкуlђын | ckt | proposed |  |  | the singular of the figures in a household's bundle of та́јӈыкут: in a tale one stands for each herdsman, and a lost one is replaced by making another | "было пастуховъ, столько та́јӈыкуlђын’овъ." |
| Аӈаӈ | ckt | proposed |  |  |  | "Разсердился Аӈаӈ / -ва́ырђын (божественное бытіе)" |
| аа́ӈку-wа́lын | ckt | proposed |  | разрѣзанной; открытой | "cut; open"; the Chukchee's mocking name for Lamut clothing, made of many separate, ill-fitting parts | "аа́ӈку-wа́lын. Чукчи насмѣхаются надъ ламутской одеждой, называя ее" |
| му́рђін | ckt | proposed |  |  | the first word of му́рђін Тенантө́мӈы, footnoted to «нашъ Творецъ» ("our Creator") in a tale | "му́рђін Тенантө́мӈы." note on the Creator, "одинъ нашъ Тво- / рецъ", in a Chukchi tale |
| отпу́стите | ru | proposed |  |  |  | "«Опять отпу́стите на сѣндуху!» / «Не отпустимъ!»"; Russian verb of the translation |
| та́ньга | ckt | ratified |  |  | printed with a Russian ending: in a creation tale two of them are sent to find who has taken the sun | "Посланы два та́ньга, разыскивать вора."; the editor's ruling 2026-12-23: a Russianization of Chukchi *taˊn˙ñɪt* "foreigner", with a Russian ending (cf. *The Chukchee*, ch. I, 1-039: "all these Taˊn˙ñɪt") |
| Ӈэ́ўс̧ӄат | ckt | proposed | Ӈэ́ўс̧ӄӓт |  |  | "Записано отъ чукчанки Ӈэ́ўс̧ӄат въ 1895 г. на р. Молондѣ." |
| Ӄо́ | ckt | proposed | Ӄо |  |  | "«Ӄо́¹)!» Пошелъ на море, принесъ тюленя." with the note "Междометіе незнанія.", in a Chukchi tale |
| по́роса | ru | proposed |  |  |  | "на русско-колымскомъ нарѣчіи «по́росъ»" |
| Ты́ркыlын | ckt | proposed |  | по́росъ | "porós", a word of the Russian Kolyma dialect; in the tale it is the reindeer bull brought with a doe | "Ты́ркыlын — на русско-колымскомъ нарѣчіи «по́росъ»"; the native word explained by the Russian one |
| по́росъ | ru | proposed |  |  |  | "Ты́ркыlын — на русско-колымскомъ нарѣчіи «по́росъ»" |
| Ме́lђы-та́ӈ̀нытан | ckt | proposed | Ме́lђы-та́н̀ӈытан |  |  | "Ме́lђы-та́ӈ̀нытан. См. Введеніе."; the Introduction: "получили у чукочъ названіе огнивныхъ таньговъ" |
| Рэ́ӄу | ckt | proposed | рэ́ӄу |  |  | "«Рэ́ӄу lѵ́мӈа²)! пришелъ ты? Я очень"; exclamation in Chukchi tales |
| Ӄо | ckt | proposed |  | не знаю |  | "«Ӄо (не знаю)! / Ты самъ виноватъ" |
| Эwы́ | ckt | proposed |  | Междометіе сомнительнаго согласія | "an interjection of doubtful assent" | "Междометіе сомнительнаго согласія." said in a Chukchi tale |
| Іw-піпы́кыlђын | ckt | proposed |  | пеструшка |  | "Іw-піпы́кыlђын — пеструшка." |
| напа́локъ | ru | proposed |  |  |  | "Большой палецъ рукавицы (русско-колымское нарѣчіе), по чукотски / а́рыłыӈын." |
| Ва́аl | ckt | proposed |  |  | a man's name: a Chukchee on the Omolon River who told several of the tales | "Разсказано чукчей Ва́аl на р. Омолонѣ." |
| Ті́ркы-ӈэ́wӓнін | ckt | proposed |  | Солнца жены | "of the Sun's wife"; in the title of a tale | "Ті́ркы-ӈэ́wӓнін lѵ́мӈыl. Солнца жены сказка." |
| Тӓ́ӄі | ckt | proposed |  |  |  | "приползла Тӓ́ӄі / -ӈэ́ўт⁴) и говоритъ"; a beetle woman in a Chukchi tale |
| ӈэ́ўт | ckt | proposed |  |  |  | "-ӈэ́ўт⁴) и говоритъ: «Охъ, берегись!"; second half of the beetle woman's name in a Chukchi tale |
| Те́ркы-ӄамчө́чын | ckt | proposed |  | солнечному лучу | "a sunbeam" (printed in the dative), along which the Sun travels up to the sky with his bride | "Покочевали по солнечному лучу²), достигли неба"; the note to that phrase gives Те́ркы-ӄамчө́чын |
| Тіркыннэ́ку | ckt | proposed |  | Солнце | "the Sun", a boy's father in a tale; the footnote says names ending in -эку are ascribed to the language of the Tanngit | "ищу / своего отца Тіркыннэ́ку³)!"; the Sun in a Chukchi tale, though "Окончаніе именъ на -эку приписывается языку таньговъ" |
| ђа́lђа-каlа́јӈын | ckt | proposed |  | птичій … дьяволъ | "bird devil", which a tale's false friend warns will carry off the Sun's wife | "нападетъ на тебя птичій"; the bird devil of this Chukchi tale, footnoted as "ђа́lђа-каlа́јӈын." on the page |
| тан-чеlђа́тыlын | ckt | proposed |  |  | the first word of тан-чеlђа́тыlын че́ðо-пыlвы́нтен ӄа́ат, footnoted «ярко краснѣющіе мѣдные олени» ("brightly reddening copper reindeer"), the Sun's herd | "тан-чеlђа́тыlын че́ðо-пыlвы́нтен ӄа́ат — ярко краснѣющіе мѣдные олени." |
| че́ðо-пыlвы́нтен | ckt | proposed |  |  | the second word of тан-чеlђа́тыlын че́ðо-пыlвы́нтен ӄа́ат, footnoted «ярко краснѣющіе мѣдные олени» ("brightly reddening copper reindeer"), the Sun's herd | "че́ðо-пыlвы́нтен ӄа́ат — ярко краснѣющіе мѣдные олени." |
| Је̂́lђы-lѵ́мӈыl | ckt | proposed |  | О мѣсяцѣ сказка | "A tale about the Moon"; the title of a tale | "Је̂́lђы-lѵ́мӈыl. О мѣсяцѣ сказка." taken down "отъ чукчи Ајӈан̀ва́т’а на р. Колымѣ" |
| ӓрӓ̀-ӈэ́wӓн | ckt | proposed |  | обманную жену | "the deceiving wife"; a beetle woman who has taken the place of the Sun's wife | "схватилъ сонную обманную жену¹), бро- / силъ ее въ пламя"; the note to it gives ӓрӓ̀-ӈэ́wӓн |
| а̀таl-ва́ырђын | ckt | proposed |  | сифилисѣ | "syphilis" (printed in the prepositional), which the burning beetle woman foretells for the people | "весь твой народъ будетъ въ сифилисѣ²)"; the note to it gives а̀таl-ва́ырђын in a Chukchi tale |
| аlара́нток | ckt | proposed |  | разсѣять скуку | "to dispel tedium"; the visit newlyweds pay the bride's father some days after the marriage, bringing harness reindeer | "При первомъ посѣщеніи аlара́нток — зять привозитъ тестю въ / даръ" |
| ры́нкур | ckt | proposed |  | брачный даръ | "marriage gift": two or three pairs of harness reindeer that the son-in-law brings his father-in-law on the first visit | "ры́нкур. При первомъ посѣщеніи аlара́нток" |
| ынпlу́wlэӈ | ckt | proposed | ынпlу́wlэӈ-јі̂́lһын |  |  | month name in a Chukchi tale: "мѣсяцемъ съуженія дней» (ынпlу́wlэӈ, чачанlо́рђын" |
| ђрое̂́lђын | ckt | proposed | ђро̀-е̂́lђын |  |  | "ынпlу́wlэӈ, чачанlо́рђын, / lееlо́рђын, ђрое̂́lђын"; in the list of month names of a Chukchi tale |
| о̀м-је̂́lһын | ckt | proposed | о̀м-је̂́lђын |  |  | "та́wтын-је̂́lђын, о̀м-је̂́lһын, нэђі̂́lђын"; month names in the Chukchi tale of the Moon |
| нэђі̂́lђын | ckt | proposed | нэ̀ђ-і̂́lђын |  |  | "о̀м-је̂́lһын, нэђі̂́lђын, / ӈэрђэђі̂́lђын" |
| ӈэрђэђі̂́lђын | ckt | proposed | ӈэ́рђэђ-і̂́lђын |  |  | "ӈэрђэђі̂́lђын, ђытһа̀-е̂́lђын, јара́ўчын" |
| јара́ўчын | ckt | proposed | јара́учын |  |  | "ђытһа̀-е̂́lђын, јара́ўчын, ӄу́уlэђ" |
| ӄу́уlэђ | ckt | proposed | ӄу́уlэђ-і̂́lһын |  |  | "јара́ўчын, ӄу́уlэђ)²). — «А когда выпущу" |
| эlу́кы̆н | ckt | proposed |  | широкій плоскій камень, на которомъ чукчанки дробятъ кости, мерзлое мясо и т. п. | "a broad flat stone on which Chukchi women crush bones, frozen meat and the like" | "эlу́кы̆н — широкій плоскій камень, на которомъ чукчанки дробятъ кости" |
| Ја́нөт-lа̀ўтен | ckt | proposed |  | Передней Головы | "of the Front Head", from the tale heading "Front Head's daughter"; the Front Head is a star, footnoted as Arcturus | "Ја́нөт-lа̀ўтен ӈэ́экык. Передней Головы дочь." heading of a Chukchi tale |
| ӈэ́экык | ckt | proposed |  | дочь | "daughter", in the tale heading "Front Head's daughter" | "ӈэ́экык. Передней Головы дочь." second word of the heading of a Chukchi tale |
| Тынпу́урђына | ckt | proposed | Тынпу́урђын |  |  | "Записано отъ чукчи Тынпу́урђына на р. Колымѣ" |
| Кітыlку́тін | ckt | proposed |  |  | the man's name Kitylkut as it stands in a tale heading, "Tale about Kitylkut"; he is a shaman rich in reindeer | "О Китылькутѣ сказка."; the title of a tale "Записано отъ чукчи Ӓму́lін’а" |
| Ӈа́ўчһын | ckt | proposed |  | работница | "woman worker": the household's servant, who brings firewood and is left behind to tend the fire | footnote on "много дровъ работница²) принесла"; in a tale "Записано отъ чукчи Ӓму́lін’а на урочищѣ Акона́йке" |
| Ве̂́lы-lа́wты-lѵ́мӈыl | ckt | proposed |  | О мертвой головѣ сказка. | "Tale of the dead head": the heading of a Chukchi tale | "О мертвой головѣ сказка."; title of a tale in the Chukchi collection, among those "Записано отъ чукчанки Кутјэ́ўт" |
| Ђырђо̀р-ра́мкын | ckt | proposed |  | Верхній человѣкъ | "the upper man": the heading of a Chukchi tale | "Верхній человѣкъ. / Женщина живетъ; у нея мужъ"; the tale is "Записано отъ чукчанки Кутјэ́ўт" |
| вађо́ | ckt | proposed |  | вотъ! | "here you are!": an exclamation, called out as things are heaped up in the sleeping-room | "Навалятъ въ пологу ... — «вађо́!»²), онъ выноситъ"; an exclamation in a tale "Записано отъ чукчанки Кутјэ́ўт" |
| Кука́lђон | ckt | proposed |  |  | a man's name: the orphan of tale 69, who goes to the upper world and gets a wife fished up from the earth | name heading a tale "Записано отъ чукчи Ка́ўно на р. Олоѣ" |
| Куква́льгонъ | ckt | proposed | Кука́lђон |  |  | "сиротка Куква́льгонъ, у него только дядя"; in a tale "Записано отъ чукчи Ка́ўно" |
| Куква́льгона | ckt | proposed | Кука́lђон |  |  | "Худо держать Куква́льгона, совсѣмъ не кормятъ"; in a tale "Записано отъ чукчи Ка́ўно" |
| Ано́йпууна | ckt | proposed |  |  | a place name: a locality on the Arctic coast in the region of the Maritime Chukchee | "«Съ Ано́йпууна³)!» — «А!» говоритъ"; footnote: "Мѣстность Ледовитаго побережья въ области приморскихъ чукочъ" |
| Нутэ́кін | ckt | proposed |  | полевой духъ |  | "Нутэ́кін кэ́lє — полевой духъ." |
| ӄаw | ckt | proposed |  | Кра-кра-кра! | "Caw, caw, caw!": the raven's cry, the form said three times | "ӄаw, ӄаw, ӄаw! вэlэ́р-ым ӄӓтчы́е̂!"; in a tale "Записано отъ чукчи Ка́ўно" |
| вэlэ́р-ым | ckt | proposed |  |  | part of the raven's warning, rendered "Better hide, they will catch up with you!" | footnoted original of the wolf's speech "а только очень далеко ушелъ" in a tale "Записано отъ чукчи Ка́ўно на р. Олоѣ" |
| ӄӓтчы́е̂ | ckt | proposed |  |  | part of the raven's warning, rendered "Better hide, they will catch up with you!" | "вэlэ́р-ым ӄӓтчы́е̂! нарајо́-ј-ђыт!"; in a tale "Записано отъ чукчи Ка́ўно" |
| нарајо́-ј-ђыт | ckt | proposed |  |  | part of the raven's warning, rendered "Better hide, they will catch up with you!" | "ӄӓтчы́е̂! нарајо́-ј-ђыт!"; in a tale "Записано отъ чукчи Ка́ўно" |
| тыlіӈіlуlэ́тјӓ̂ӄ | ckt | proposed |  | я чувствую дрожь въ сердцѣ |  | "тыlіӈіlуlэ́тјӓ̂ӄ — я чувствую дрожь въ сердцѣ." |
| ђајынlеlа́lен | ckt | proposed |  |  | part of the phrase rendered "breathes smoke", said of a wolf | "ђајынlеlа́lен ђанlыwђенто́lен."; footnoted original in a tale "Записано отъ чукчи Ка́ўно" |
| ђанlыwђенто́lен | ckt | proposed |  |  | part of the phrase rendered "breathes smoke", said of a wolf | "ђајынlеlа́lен ђанlыwђенто́lен."; footnoted words of a tale "Записано отъ чукчи Ка́ўно на р. Олоѣ" |
| петра́ӈ | ckt | proposed |  | моховое пастбище, снѣгъ котораго ископанъ оленьимъ стадомъ |  | "петра́ӈ — моховое пастбище, снѣгъ котораго ископанъ оленьимъ стадомъ" |
| а̂ттоорра́lын | ckt | proposed |  | Переднедомный | "the Front-House one": the man who proposes the ball game to the newly arrived son-in-law of a rear neighbour | footnote to the tale "Записано отъ чукчи Ка́ўно на р. Олоѣ въ 1895 году" |
| Ка́lа-lѵ́мӈыl | ckt | proposed |  | О Кэ́lє сказка. | "Tale of the Kele": the heading of several Chukchi tales | "О Кэ́lє сказка."; title of Chukchi tales, e.g. one "Записано отъ чукчанки Кутјэ́ўт" |
| Ваатту́wђе | ckt | proposed |  |  | a man's name: a Chukchi who told tales at Sukharnoye and on the Omolon | teller's name: "Записано отъ чукчи Ваатту́wђе на урочищѣ Сухарномъ" |
| рычва́lђын | ckt | proposed |  | крупная личинка оленьяго овода |  | "рычва́lђын — крупная личинка оленьяго овода" |
| јӓӄӄӓ́ј | ckt | proposed |  |  | part of the phrase rendered "not for life but for death shall we go" | "јӓӄӄӓ́ј ѵм јађтаlе́н̀вө, ве́н̀вө мы̆нэ́wкэнмык."; footnote in a tale "Записано отъ чукчи Баде" |
| јађтаlе́н̀вө | ckt | proposed |  |  | part of the phrase rendered "not for life but for death shall we go" | "ѵм јађтаlе́н̀вө, ве́н̀вө"; footnote in a tale "Записано отъ чукчи Баде въ 1897 году" |
| ве́н̀вө | ckt | proposed |  |  | part of the phrase rendered "not for life but for death shall we go" | "јађтаlе́н̀вө, ве́н̀вө мы̆нэ́wкэнмык."; in a tale "Записано отъ чукчи Баде" |
| мы̆нэ́wкэнмык | ckt | proposed |  |  | part of the phrase rendered "not for life but for death shall we go" | "ве́н̀вө мы̆нэ́wкэнмык."; in a tale "Записано отъ чукчи Баде въ 1897 году" |
| Ме́тыӈо-lѵ́мӈыl | ckt | proposed |  | О Ме́тыӈо сказка. | "Tale of Metyngo": the heading of a Chukchi tale | "О Ме́тыӈо сказка. / Приморскій житель"; the tale is "Записано отъ чукчи Пађа́нто въ Анюйской крѣпости" |
| Ӄон-реðо́та | ckt | proposed |  | вытащивъ одну руку изъ рукава внутрь | "having drawn one arm out of the sleeve to the inside": a habitual Chukchi posture, made easy by the wide sleeves | "Чукчи любятъ втягивать руки внутрь мѣховой рубахи"; again "Одна изъ при- / вычныхъ позъ чукчи" |
| Ђы | ckt | proposed | ђы |  |  | "Ђы, увеземъ и женъ, — пусть на суднѣ сидятъ!"; a cry or interjection in Chukchi tales, e.g. "Записано отъ чукчи Пађа́нто" |
| ђы | ckt | proposed |  |  | a cry in the tales, often said three times: a groan of pain, also uttered on waking or before a proposal | "охаетъ: «ђы, ђы, ђы! / Пришли вы?»"; a groan or cry in Chukchi tales |
| ӈі́ны-ны́мнымін | ckt | proposed |  |  | part of the phrase rendered "swift-footed dweller", said of a sick wolf | footnote on the words "Вдвоемъ съ Ме́тыӈо побѣжали за оле-" in a tale "Записано отъ чукчи Пађа́нто" |
| ӄlауl | ckt | proposed |  |  | part of the phrase rendered "swift-footed dweller", said of a sick wolf | "ӈі́ны-ны́мнымін ӄlауl."; footnote in a tale "Записано отъ чукчи Пађа́нто въ Анюйской крѣпости" |
| Пађа́нто | ckt | proposed |  |  | a man's name: a Chukchi who told tales at the Anyui fortress | teller's name: "Записано отъ чукчи Пађа́нто въ Анюйской крѣпости" |
| Ӄо́l | ckt | proposed |  |  | opens each of the two clauses rendered "one howled, the other wept" | "Ӄо́l ѵм коlа́тје̂, ӄо́l ѵм терђа́тје̂"; glossed "т. е. волкъ завылъ" in the tale "О Ме́тыӈо сказка" |
| коlа́тје̂ | ckt | proposed |  |  | the verb of the first of two parallel clauses, rendered as a whole "the wolf howled" | "ѵм коlа́тје̂, ӄо́l ѵм терђа́тје̂"; rendered "т. е. волкъ завылъ" in the tale "О Ме́тыӈо сказка" |
| ӄо́l | ckt | proposed | Ӄо́l |  |  | "коlа́тје̂, ӄо́l ѵм терђа́тје̂"; footnote in the tale "О Ме́тыӈо сказка" |
| терђа́тје̂ | ckt | proposed |  |  | the verb of the second of two parallel clauses, rendered as a whole "and Metyngo wept" | "ӄо́l ѵм терђа́тје̂, Ме́тыӈо"; rendered "а Ме́- / тыӈо заплакалъ" in the tale "О Ме́тыӈо сказка" |
| э́јwээј | ckt | proposed |  | милостыннымъ мясомъ | "alms meat": meat given in charity | footnote on "питаются только милостыннымъ мясомъ²)" in a tale "Записано отъ чукчанки Кутјэ́ўт" |
| пэ́куl | ckt | proposed |  | круглый ножъ изъ котельной жести, который употребляется для свѣжеванія тюленьихъ тушъ |  | "пэ́куl — круглый ножъ изъ котельной жести" |
| эчу́уlђын | ckt | proposed |  | Ночной сосудъ | "chamber pot" | "Всталъ Кэ́lє, взялъ эчу́уlђын³)"; in a tale "Записано отъ чукчанки Кутјэ́ўт" |
| Э-э́ | ckt | proposed |  |  | the answering call from inside a tent when the dogs bark | "Залаяли медвѣжьи собаки. «Э-э́!» отвѣчаетъ извнутри"; in a tale "Записано отъ чукчанки Ӈэ́ўс̧ӄӓт" |
| Како́ | ckt | proposed |  | Междометіе удивленія | "an interjection of surprise" | "Како́, како́, кӓкучу́тӓ на́нмы-ѵм. Аллитерація."; footnote elsewhere "Междометіе удивленія" |
| како́ | ckt | proposed | Како́ |  |  | "Како́, како́, кӓкучу́тӓ на́нмы-ѵм. Аллитерація."; the exclamation in Chukchi tales |
| Ђэ-э | ckt | proposed |  |  | an exclamation of the Kele host in a tale, at guests coming in | "Вошли въ пологъ. «Ђэ-э!» — / «Нѣтъ, это мы!»"; in a tale "Записано отъ чукчанки Ӈэ́ўс̧ӄӓт" |
| тэ́ӈычһын | ckt | proposed |  | деревянная палочка для того, чтобы поправлять пламя лампы |  | "тэ́ӈычһын — деревянная палочка для того, чтобы поправлять пламя лампы" |
| муwіріту́ӓ̂ӄ | ckt | proposed |  |  | footnoted at the words "I will eat a soul", said by a Kele to a girl | "муwіріту́ӓ̂ӄ!"; footnoted original in a tale "Записано отъ чукчанки Ӈэ́ўс̧ӄӓт" |
| ђыны́к | ckt | proposed |  |  | part of the phrase rendered "I will be your companion in boredom here" | "ђыны́к ѵм емӈо̀l-тө́мђө мі́тјӓ̂к."; in a tale "Записано отъ чукчанки Ӈэ́ўс̧ӄӓт" |
| емӈо̀l-тө́мђө | ckt | proposed |  |  | part of the phrase rendered "I will be your companion in boredom here" | "ѵм емӈо̀l-тө́мђө мі́тјӓ̂к."; footnote in a tale "Записано отъ чукчанки Ӈэ́ўс̧ӄӓт въ 1895 г." |
| мі́тјӓ̂к | ckt | proposed |  |  | part of the phrase rendered "I will be your companion in boredom here" | "емӈо̀l-тө́мђө мі́тјӓ̂к."; footnote in a tale "Записано отъ чукчанки Ӈэ́ўс̧ӄӓт" |
| Wуј | ckt | proposed |  | Междометіе отвѣтнаго отклика | "an interjection of answering response": the reply to a call | "«Нэнэ́н!» — «Wуј?»"; footnote: "Междометіе отвѣтнаго отклика" |
| кӓкучу́тӓ | ckt | proposed |  |  | part of an alliterating phrase footnoted to the words "killed with a talinka (knife)" | "Како́, како́, кӓкучу́тӓ на́нмы-ѵм. Аллитерація." |
| на́нмы-ѵм | ckt | proposed |  |  | part of an alliterating phrase footnoted to the words "killed with a talinka (knife)" | "кӓкучу́тӓ на́нмы-ѵм. Аллитерація."; footnote to a tale "Записано отъ чукчанки Ӈэ́ўс̧ӄӓт" |
| Какочо́lђын | ckt | proposed |  | разновидность голубики |  | "Аллитерація. Какочо́lђын — разновид- / ность голубики." |
| wерка́wер | ckt | proposed |  | «заструга» … Сугробъ снѣга, наметенный вѣтромъ, съ навѣтренной стороны затвердѣвшій и нависшій надъ почвой, а съ подвѣтренной стороны пологій | "zastruga" (the local Russian dialect word): a snowdrift piled by the wind, hardened and overhanging on the windward side, sloping on the lee side | "wерка́wер, на мѣстномъ русскомъ нарѣчіи «заструга»" |
| Ну̀тэ-lэ́јwуlын | ckt | proposed |  | полеходящая | "walking the open country" (said of her; the masculine is used of him); of a woman and a man who roam the land hunting and gathering | footnote 4 to a tale "Записано отъ чукчи Ва́аl въ 1895 г." |
| Wу́с̧ӄы-ну́тэк | ckt | proposed |  | Темной странѣ | "(in) the Dark Land"; where a woman lives whom the hero of a tale goes to match himself against | footnote on the words "всѣ кости отдѣлились отъ мяса" of a tale "Записано отъ чукчи Ва́аl" |
| Нана́на-ка́lа-lѵ́мӈыl | ckt | proposed |  | О малюткѣ Кэ́lє сказка | "A tale about the little child kele"; title of tale 76 | "О малюткѣ Кэ́lє сказка."; the tale is "Записано отъ чукчанки Кутјэ́ўт" |
| Ађа́ | ckt | proposed |  |  | the cry of a nursing infant in a tale, which a kele echoes from afar | "Плачетъ, сося, младенецъ: «Ађа́! ађа́! ађа́!»"; the infant's cry in a tale "Записано отъ чукчанки Кутјэ́ўт" |
| ађа́ | ckt | proposed |  |  | the cry of a nursing infant in a tale, which a kele echoes from afar | "младенецъ: «Ађа́! ађа́! ађа́!»"; a cry in a tale "Записано отъ чукчанки Кутјэ́ўт" |
| ђа | ckt | proposed |  |  | the end of the kele's answering call in a tale, echoing the infant's cry | "откликается: «Ађа́, ђа!» Приблизился Кэ́lє"; in a tale "Записано отъ чукчанки Кутјэ́ўт" |
| ђо | ckt | proposed |  |  | the shout of the kele in a tale as it comes close | "Приблизился Кэ́lє, кричитъ: «ђо! ђо!» тутъ близко"; in a tale "Записано отъ чукчанки Кутјэ́ўт" |
| Ја́рар-lѵ́мӈыl | ckt | proposed |  | Сказка о бубнѣ | "The tale of the drum"; title of tale 77 | "Сказка о бубнѣ."; title of a tale "Записано отъ чукчи Пађа́нто въ Анюйской крѣпости" |
| ђѵмы́wміткін | ckt | proposed |  | какъ разъ столько, сколько мнѣ нужно |  | "ђѵмы́wміткін — какъ разъ столько, сколько мнѣ нужно" |
| Wапыс̧ӄа̂́-lа̀ўl-lѵ́мӈыl | ckt | proposed |  | Сказка о Чесоточномъ шаманѣ | "The tale of the Itchy (Scabby) shaman"; title of tale 78 | "Сказка о Чесоточномъ шаманѣ."; a tale of the Chukchi collection, "Былъ великій шаманъ, именемъ Мээ́мђын, оленный человѣкъ" |
| Мээ́мђын | ckt | proposed |  |  | a man's name in a tale: a great shaman, a reindeer man of the middle country, whose only son dies | "великій шаманъ, именемъ Мээ́мђын, оленный человѣкъ" |
| һѵні́lыт | ckt | proposed |  | работниковъ | "workers"; the two workers the shaman calls and sends out | footnote on the words "призвалъ двухъ работниковъ¹)" in the tale "Сказка о Чесоточномъ шаманѣ" |
| Wапыс̧ӄа̂́-lа̀ўl | ckt | proposed |  | Чесоточный человѣкъ | "Itchy (Scabby) man"; the great shaman of a tale who lives where earth and sky meet | footnote on "Сказали въ утробѣ своей⁵)" in the tale "Сказка о Чесоточномъ шаманѣ" |
| Јє̂-пкіт | ckt | proposed |  |  | the first word of Јє̂-пкіт тэ́ђын, footnoted to "the limit of reach of the heavens", where the Itchy shaman's houses stand | "Јє̂-пкіт тэ́ђын."; footnoted original in the tale "Сказка о Чесоточномъ шаманѣ" |
| тэ́ђын | ckt | proposed |  |  | the second word of Јє̂-пкіт тэ́ђын, footnoted to "the limit of reach of the heavens", where the Itchy shaman's houses stand | "Јє̂-пкіт тэ́ђын."; footnote in the Chukchi tale "Сказка о Чесоточномъ шаманѣ" |
| Рэ́ты | ckt | proposed |  |  | the first word of Рэ́ты мыђітэс̧ӄі́wкӓ̂н, footnoted to "I will look in a trance", said by a shaman about to drum | "Рэ́ты мыђітэс̧ӄі́wкӓ̂н."; footnoted original in the tale "Сказка о Чесоточномъ шаманѣ" |
| мыђітэс̧ӄі́wкӓ̂н | ckt | proposed |  |  | the second word of Рэ́ты мыђітэс̧ӄі́wкӓ̂н, footnoted to "I will look in a trance", said by a shaman about to drum | "Рэ́ты мыђітэс̧ӄі́wкӓ̂н."; footnote in the Chukchi tale "Сказка о Чесоточномъ шаманѣ" |
| Ӄӓlэlвы́нчыку | ckt | proposed |  |  | the first word of Ӄӓlэlвы́нчыку ні́ўӄӓэт, footnoted to "they said in their belly", of guests speaking inwardly | "Ӄӓlэlвы́нчыку ні́ўӄӓэт."; footnoted original in the tale "Сказка о Чесоточномъ шаманѣ" |
| ні́ўӄӓэт | ckt | proposed |  |  | the second word of Ӄӓlэlвы́нчыку ні́ўӄӓэт, footnoted to "they said in their belly", of guests speaking inwardly | "Ӄӓlэlвы́нчыку ні́ўӄӓэт."; footnote in the Chukchi tale "Сказка о Чесоточномъ шаманѣ" |
| Каlче́lђыт | ckt | proposed |  | бѣлоголовые жуки | "white-headed beetles"; among the insects that crawl on the earth | "Каlче́lђыт, мѵђ-ђытка́lыт, ђыто̀-каlе́lыт"; footnoted original in the tale "Сказка о Чесоточномъ шаманѣ" |
| мѵђ-ђытка́lыт | ckt | proposed |  | сороконожки | "centipedes"; among the insects that crawl on the earth | "мѵђ-ђытка́lыт, ђыто̀-каlе́lыт, тӓ́ӄі-ӈэ́ўтті."; footnote in the Chukchi tale "Сказка о Чесоточномъ шаманѣ" |
| ђыто̀-каlе́lыт | ckt | proposed |  | пестробоки | "motley-sides"; named among the insects that crawl on the earth | "ђыто̀-каlе́lыт, тӓ́ӄі-ӈэ́ўтті."; footnote on the words "А лежащую на полдень" |
| тӓ́ӄі-ӈэ́ўтті | ckt | proposed |  | черные жуки | "black beetles"; among the insects that crawl on the earth | "ђыто̀-каlе́lыт, тӓ́ӄі-ӈэ́ўтті."; footnote on the words "А лежащую на полночь" |
| ђаlђа̀-ӈа́ў | ckt | proposed |  | чудовище съ птичьими крыльями, женскимъ лицомъ и грудью и желѣзно-когтистыми лапами, питающееся душами людей |  | "ђаlђа̀-ӈа́ў — чудовище съ птичьими крыльями, женскимъ лицомъ" |
| Рэ́ккэт | ckt | proposed |  | чудовища съ медвѣжьей пастью и огромными парусообразными ушами, способными уловить малѣйшій шорохъ |  | "Рэ́ккэт — чудовища съ медвѣжьей пастью" |
| Мээ́мђыномъ | ckt | proposed |  |  | the shaman Мээ́мђын of the tale, with a Russian case ending | "Посмотрѣлъ на кучу / гнили передъ Мээ́мђыномъ"; the shaman "именемъ Мээ́мђын, оленный человѣкъ" |
| Ђы-ђы-ђы | ckt | proposed |  |  | a cry in a tale: of the revived boy, and of an owl and a raven kicked in the dark | "«Ђы-ђы-ђы», сказалъ парень и сѣлъ на оленьей шкурѣ"; a cry in the tale "Сказка о Чесоточномъ шаманѣ" |
| тэ́ђріӈӓ | ckt | proposed |  | гарпунъ | "harpoon" | "тамъ лежитъ гарпунъ (тэ́ђріӈӓ)" |
| Ӈарђыноlо́т | ckt | proposed |  | Наружные | "Outer ones!"; the first word of the call for the chamber vessel in a tale | "Ӈарђыноlо́т! эчууlђы́н¹)!"; footnote renders it "«Наружные! урильникъ!»" |
| эчууlђы́н | ckt | proposed |  | урильникъ | "chamber pot"; called for in a tale by one who needs to urinate | "«Ӈарђыноlо́т! эчууlђы́н¹)!» — «Wађо́!»"; footnote renders it "«Наружные! урильникъ!»" |
| Wађо́ | ckt | proposed |  | Вотъ, возьми! | "Here, take it!" | "мочиться. «Ӈарђыноlо́т! эчууlђы́н¹)!» — «Wађо́!»"; an exclamation in Chukchi tales |
| Ӈарђы | ckt | proposed |  |  | the first half of Ӈарђыноlо́т, broken at the page end | "мочиться, скажи, я подамъ сосудъ!» Захотѣлъ мочиться. «Ӈарђы-"; footnote renders the call "«Наружные! урильникъ!»" |
| Рычва́lђын | ckt | proposed |  | проѣденное личинкой овода | "eaten through by a gadfly larva"; said of the far-off opening through which light shines | footnote on "какъ проѣденное личинкой овода²)" in the tale "Сказка о Чесоточномъ шаманѣ" |
| ноlо́т | ckt | proposed |  |  | the second half of Ӈарђыноlо́т, carried over from the page before | "ноlо́т! эчууlђо́н!» — «Wађо́!»"; the end of the call footnoted "«Наружные! урильникъ!»" |
| эчууlђо́н | ckt | proposed |  | урильникъ | "chamber pot"; the call as repeated in the tale | "эчууlђо́н!» — «Wађо́!» протянулъ ему другую лапу"; footnote renders the call "«Наружные! урильникъ!»" |
| Эђэ́й | ckt | proposed |  |  | the reply of assent in Chukchi tales, given to a request or proposal | "«Эђэ́й, согласенъ!» Ушли въ стадо"; the reply of assent in Chukchi tales |
| Lэwт-у́ттуут | ckt | proposed |  | дерево съ головой |  | "Lэwт-у́ттуут — дерево съ головой, на русско-колымскомъ нарѣчіи «ко- / кора»" |
| Мӈе́ырђын | ckt | proposed |  | особый обрядъ, справляемый надъ добычей промысла |  | "Мӈе́ырђын — особый обрядъ, справляемый надъ добычей промысла" |
| Ко́неӈа-lѵ́мӈыl | ckt | proposed |  | О Ку́ніӈӓ сказка | "A tale about Ку́ніӈӓ"; title of tale 79 | "О Ку́ніӈӓ сказка."; the tale is "Записано отъ чукчи Пеlа́wђе въ Нижнеколымскѣ" |
| Ку́ніӈӓ | ckt | proposed |  |  | a man's name: the hero of a tale, the youngest brother, a mischief-maker and a great sea hunter | "У Ку́ніӈӓ семь братьевъ; онъ самый младшій"; the tale is "Записано отъ чукчи Пеlа́wђе" |
| lѵ́мӈӓ | ckt | proposed |  |  | the second word of Рэ́ӄу lѵ́мӈӓ, footnoted as "excellent!", said to arriving guests | "«Рэ́ӄу lѵ́мӈӓ²), гости! Кто вы?»"; footnoted "Рэ́ӄу lѵ́мӈа — отлично!" in a tale "Записано отъ чукчи Пеlа́wђе" |
| Кі́вlэт | ckt | proposed |  | мѣстн. русск. нар. рудянка: кровяная похлебка |  | "Кі́вlэт — мѣстн. русск. нар. рудянка: кровяная похлебка" |
| Пеlа́wђе | ckt | proposed |  |  | a man's name: the Chukchee from whom a tale was written down at Nizhne-Kolymsk | teller's name: "Записано отъ чукчи Пеlа́wђе въ Нижнеколымскѣ" |
| Ры́нтеў-lѵ́мӈыl | ckt | proposed |  | О Ры́нтеў сказка | "A tale about Ры́нтеў"; title of tale 80 | "О Ры́нтеў сказка. / Жилъ старикъ безъ дѣтей" |
| Аӈа̀н-р̌а́чвѵӈкен | ckt | proposed |  |  | the first word of the Chukchi title of tale 81, "A tale about the contest of shamans" | title of a Chukchi text: "Аӈа̀н-р̌а́чвѵӈкен lѵ́мӈыl. О состязаніи шамановъ сказка" |
| Инэ́тлиӈэӈъ | ckt | proposed |  |  | a shaman of a tale, living on an island across the sea, rival of the Nuukan shaman | a shaman of a Chukchi tale, unmarked: "другой Инэ́тлиӈэӈъ¹) / на островѣ за моремъ" |
| Іӈэ́łыlын | ckt | proposed |  |  | the native form given in a footnote for the name of the shaman Инэ́тлиӈэӈъ | footnote giving the native form of the name in the tale: "1) Іӈэ́łыlын. Ну́укан" |
| Ну́укан | ckt | proposed |  | поселокъ на мысу Вежнева |  | unmarked in a Chukchi tale: "Ну́укан — поселокъ на мысу Вежнева" |
| Кэlэӈэ́wӓн | ckt | proposed |  | женѣ изъ рода Кэ́lє | "a wife of the kele race"; each of the two rival shamans has one besides his other wife | footnote to the tale's words "по женѣ изъ рода Кэ́lє" |
| Пэрру́нэр | ckt | proposed |  | Uria Brünnichi | a little bird of the seashore, the first kele of a shaman in a tale | a spirit of the Chukchi tale: "маленькой птичкѣ Пэрру́нэр¹)" |
| Ко́ | ckt | proposed |  |  | an exclamation in a tale; the answer the face on the wall gives when asked where the husband is | exclamation in a Chukchi tale: "(говоритъ лицо со стѣны)" after "«Ко́!»" |
| Wуу́п | ckt | proposed |  |  | the sound a little bird makes with its beak as it swallows a man, in a tale | onomatopoeia in a Chukchi tale: "птичка сдѣлала носомъ: «Wуу́п!»" |
| Пэрру́пэр | ckt | proposed |  | птичка | "little bird"; the shaman's kele that carries off his rival | a bird of the Chukchi tale: "сидитъ птичка Пэрру́пэр" |
| Kjelmann | none | proposed |  |  | "according to Kjelmann": the authority cited for the bird name Uria Brünnichi | a European author's name with a Russian ending, in a reference: "Uria Brünnichi (по Kjelmann’у)" |
| Kjellmann | none | proposed |  |  | the authority cited for a plant name (Oxyria digyna, 1-355) and in a note on 1-350 | a European author's name with a Russian ending, in a reference: "по опредѣленію Kjellmann’а — Oxyria digyna" (1-355) |
| Рӓ́нут | ckt | proposed |  | что именно? | "what exactly?" | footnote giving the native words of the Chukchi tale: "1) Рӓ́нут, ӄо́, рӓ́нут?" |
| ӄо́ | ckt | proposed |  | не знаю! | "I don't know!" | footnote to the tale's "что именно? не знаю!": "Рӓ́нут, ӄо́, рӓ́нут?" |
| рӓ́нут | ckt | proposed |  |  | in the footnoted original behind “what exactly? I don't know!”, said of the man who comes out from under the cliff | footnote giving the native words: "Рӓ́нут, ӄо́, рӓ́нут?" |
| Эђэ-э́-й | ckt | proposed |  |  | the sigh of the uncle when he is taken out of the kettle, brought back to life | a sigh in a Chukchi tale: "«Эђэ-э́-й!» вздохнулъ дядя" |
| Lэlу́твыlы-ну́тэнут | ckt | proposed |  | земля бородатыхъ |  | "Чукчи называютъ американскихъ, / корабельщиковъ-китолововъ «бородачами»" |
| lеlу́твыlын | ckt | proposed |  | бородачами | “bearded men”; the Chukchi name for American ship crews and whalers | "Чукчи называютъ американскихъ, / корабельщиковъ-китолововъ «бородачами» — lеlу́твыlын" |
| Тоо́к | ckt | proposed |  |  | an exclamation in a tale at a sudden movement: a girl drops down after a bird, a shaman takes flight | onomatopoeia in a Chukchi tale: "Дѣвушка упала вслѣдъ. Тоо́к!" |
| Чэ́ӈэ | ckt | proposed |  |  | a man's name: a Chukchi from whom tales were recorded, on the Rossomashya river and at Anyui | a Chukchi teller: "Записано отъ чукчи Чэ́ӈэ на р. Россомашьей" |
| Куку́lпынін | ckt | proposed |  |  | the shaman Куку́lпын's name in the form it takes in the title “Tale of the warty shaman” | title of a Chukchi text: "Куку́lпынін lѵ́мӈыl. Сказка о бородавчатомъ шаманѣ" |
| Ђу́к | ckt | proposed |  |  | an exclamation that opens or breaks into speech in the tales | exclamation in the speech of a Chukchi tale: "Говоритъ Тяпкинскій шаманъ женѣ: «Ђу́к!" |
| Куку́льпына | ckt | proposed | Куку́lпын |  |  | a shaman of the Chukchi tale: "Куку́льпына шамана увидѣть не могъ" |
| Ђуу́п | ckt | proposed |  |  | the sound as the shaman, turned into a small falcon, flies off | onomatopoeia in a Chukchi tale: "Ђуу́п! Улетѣлъ." |
| По́утына | ckt | proposed |  |  | a place beyond the edge of the earth, past the farthest cape, where the shaman flies; in the Russian genitive | a place in the Chukchi tale, unmarked: "у По́утына дальше крайняго мыса" |
| ке́куръ | ru | proposed |  |  |  | a Russian word for a rock pillar in the translation, explained in Russian: "сѣлъ на ке́куръ⁴) надъ прилав- / комъ" |
| Тэ́пӄӓн | ckt | proposed |  | Тяпка | “Tyapka”, a place on the Arctic coast, home of one of the two rival shamans | footnote naming the place in the tale: "Тэ́пӄӓн на Ледовитомъ побережьѣ" |
| Кэ́ўмын | ckt | proposed |  |  | a cape on the American mainland opposite Nuukan, home of the warty shaman | unmarked place name of the Chukchi tale: "Кэ́ўмын на Американскомъ материкѣ" |
| Рэ́ўlын | ckt | proposed |  | мелкій соколъ |  | native word of the Chukchi tale set against the Russian one: "мелкій соколъ, у русскихъ носить имя мышеловки" |
| Перка́пер | ckt | proposed |  | столпообразные утесы |  | native word footnoting the Chukchi tale: "Перка́пер — столпообразные утесы" |
| Тытэ́ӈэтвэрін | ckt | proposed |  | Чудной человѣкъ | “a strange man”; Kukulpyn's remark on the shaman who wants to see him | footnote giving the native wording of the tale's "Чудной человѣкъ¹)": "1) Тытэ́ӈэтвэрін." |
| рэlу́ӈыӓ̂н | ckt | proposed |  |  | in the footnoted original of Kukulpyn's taunt “you wanted to see Kukulpyn! What a one you are!” | footnote giving the native words of the Chukchi tale: "Куку́lпын рэlу́ӈыӓ̂н. Мі́ӈкрі ва́lе-ђыт?" |
| Мі́ӈкрі | ckt | proposed |  |  | in the footnoted original of the taunt “what a one you are!” | footnote to the tale's "Какой-же ты, право²)!": "Мі́ӈкрі ва́lе-ђыт?" |
| ва́lе-ђыт | ckt | proposed |  |  | in the footnoted original of the taunt “what a one you are!” | footnote giving the native words of the tale: "Мі́ӈкрі ва́lе-ђыт?" |
| Єкурђам | ckt | proposed |  |  | the last word of the footnoted original of Kukulpyn's taunt at the one who could not overcome the rock pillar | footnote giving the native words of the tale: "Мі́ӈкрі ва́lе-ђыт? ... Єкурђам." |
| Рэўlы-кэ́lє | ckt | proposed |  | Духа-Мышеловку | “the Mousehawk Spirit” (a small falcon), the spirit a shaman travels by | footnote to the tale's "Духа-Мышеловку³)": "3) Рэўlы-кэ́lє мыја́аа̂н." |
| мыја́аа̂н | ckt | proposed |  |  | in the footnoted original of the answer “the Mousehawk Spirit”, to which spirit will be used for the journey | footnote giving the native words of the tale: "Рэўlы-кэ́lє мыја́аа̂н." |
| Пенака́lђын | ckt | proposed |  | красную кисть | “a red tassel”, hung on one end of a wooden fork | footnote to the tale's "красную кисть⁴)": "4) Пенака́lђын." |
| Јэ́ті | ckt | proposed |  | Пришелъ? | “Have you come?”; the question of the greeting exchanged when a guest arrives | native greeting of the Chukchi tale: "замѣняетъ обмѣнъ привѣтствій при приходѣ гостя" |
| Тыјэ́тјӓ̂ӄ | ckt | proposed |  | замѣняетъ обмѣнъ привѣтствій при приходѣ гостя |  | "Тыјэ́тјӓ̂ӄ — замѣняетъ обмѣнъ привѣтствій при приходѣ гостя" |
| Ту́мђын | ckt | proposed |  |  | one word of the footnoted original of “So you can sleep successfully with another's devil wife?” | footnote giving the native words of the Chukchi tale: "2) Ту́мђын ым кэ́lэ-ӈэ́wӓн" |
| кэ́lэ-ӈэ́wӓн | ckt | proposed |  |  | one word of the footnoted original of “So you can sleep successfully with another's devil wife?” | footnote giving the native words of the Chukchi tale: "Ту́мђын ым кэ́lэ-ӈэ́wӓн мэ́чєӈ̀къ" |
| мэ́чєӈ̀къ | ckt | proposed |  |  | one word of the footnoted original of “So you can sleep successfully with another's devil wife?” | footnote giving the native words of the Chukchi tale: "кэ́lэ-ӈэ́wӓн мэ́чєӈ̀къ рэнд̀іlӄӓтэ́wӈын?" |
| рэнд̀іlӄӓтэ́wӈын | ckt | proposed |  |  | one word of the footnoted original of “So you can sleep successfully with another's devil wife?” | footnote giving the native words of the Chukchi tale: "мэ́чєӈ̀къ рэнд̀іlӄӓтэ́wӈын?" |
| ђууп | ckt | proposed |  |  | the sound of a shaman drawing in with his lips, by which he pulls a bowl to him or swallows people | onomatopoeia in a Chukchi tale: "потянулъ / губами: «ђууп!»" |
| Lэlу́твыlін | ckt | proposed |  | бородатый | “bearded”, in “the bearded chief” of the American city; the Chukchi call Americans the bearded ones | "Lэlу́твыlін э́рэм. Чукчи называютъ американцевъ бородатыми" |
| Аӈо́чырђе-ђыт | ckt | proposed |  | Причина заботы ты | “you cause of trouble!”, said by one shaman to his companion | footnote giving the native words of the Chukchi tale: "2) Аӈо́чырђе-ђыт." |
| Нэнэ́нэӄӓј | ckt | proposed |  | Малютка |  | title of a Chukchi text: "Нэнэ́нэӄӓј. Малютка." |
| Ђо́ | ckt | proposed |  | Обычные окрики при пріѣздѣ гостя, если хозяева сидятъ въ пологу | “the usual calls at a guest's arrival, if the hosts are sitting in the sleeping-tent”; the guest's call, also the reply when one is called | footnote on the cries of the tale: "Обычные окрики при пріѣздѣ гостя" |
| Еlо́ | ckt | proposed |  | Обычные окрики при пріѣздѣ гостя, если хозяева сидятъ въ пологу | “the usual calls at a guest's arrival, if the hosts are sitting in the sleeping-tent”; the call that answers the guest's | the footnoted answering cry: "Обычные окрики при пріѣздѣ гостя, если хозяева сидятъ въ пологу" |
| Нэ́тэн | ckt | proposed |  | Приморскіе чукотскіе поселки | “coastal Chukchi villages” | "Приморскіе чукотскіе поселки Нэ́тэн и Нэ́тэ-ӄэ́ӈычвын" |
| Нэ́тэ-ӄэ́ӈычвын | ckt | proposed |  | Приморскіе чукотскіе поселки | “coastal Chukchi villages” | "Приморскіе чукотскіе поселки Нэ́тэн и Нэ́тэ-ӄэ́ӈычвын" |
| Кичэ́тунъ | ckt | proposed |  | Приморскій чукотскій поселокъ | “a coastal Chukchi village” | "Поди въ Кичэ́тунъ²)", footnoted like Энурмынъ as "Приморскій чукотскій поселокъ" |
| Кичэ́туна | ckt | proposed | Кичэ́тунъ |  |  | the coast village of the tale: "на одной рукѣ жена изъ Кичэ́туна" |
| Эну́рмына | ckt | proposed |  | Приморскій чукотскій поселокъ | “a coastal Chukchi village”; in the Russian genitive | the coast village of the tale: "на другой рукѣ жена / изъ Эну́рмына" |
| Нэнэ́н | ckt | proposed |  |  | the name by which the hero of the tale “The Little One” is cried out to and called | the hero's name and cries in a Chukchi tale: "«Нэнэ́н! Умираемъ!»" |
| Нэпэ́н | ckt | proposed | Нэнэ́н |  |  | a call in a Chukchi tale: "крикнулъ ему, не слышно для другихъ: «Нэпэ́н!»" |
| Имэ́линѣ | ckt | proposed |  | Островъ противъ Нуукана | “an island opposite Nuukan”; in the Russian locative | unmarked island of the Chukchi tale: "Старичекъ съ племянницей на Имэ́линѣ²)" |
| Нэнэ́ну | ckt | proposed | Нэнэ́н |  |  | the hero of the Chukchi tale: "Прилетѣлъ къ Нэнэ́ну, спряталъ въ снѣгу" |
| І́нэпі | ckt | proposed |  | гарпунъ | “harpoon”, the one the old man makes of walrus ivory and wood | footnote to the island in the tale, "Островъ противъ Нуукана": "3) І́нэпі." |
| Нэнэ́на | ckt | proposed | Нэнэ́н |  |  | the hero of the Chukchi tale: "Выпросилъ у Нэнэ́на штаны" |
| Муłу́wђін | ckt | proposed |  |  | the form of the name Муłу́wђі in the tale title “Muluwgi's son” | title of a Chukchi text: "Муłу́wђін э́кык. Муłу́wђі сынъ." |
| э́кык | ckt | proposed |  | сынъ | “son”, in tale titles | title of a Chukchi text: "Ку́ркыlін э́кык. Куркыля сынъ." |
| Ђумні́н | ckt | proposed |  |  | in the footnoted “Ђумні́н пі́lђын”, “my throat”: the Kele says the dog gives him the means to fill his throat | footnote giving the native words: "Ђумні́н пі́lђын — мое горло" |
| пі́lђын | ckt | proposed |  | мое горло |  | "Ђумні́н пі́lђын — мое горло" |
| Муту́wђі | ckt | proposed | Муłу́wђі |  |  | a person of the Chukchi tale: "Муту́wђі сказалъ: ‚Эту женщину достань!‘" |
| Ђі́тһіlын | ckt | proposed |  |  | in the footnoted original of the statement that Dawn and Evening Light are wife-mates | footnote giving the native words of the Chukchi tale: "1) Ђі́тһіlын є́ррі Тӈа́ырђын" |
| Ја́ат-lа́ўт | ckt | proposed |  | Вега (звѣзда) |  | native star name footnoting the Chukchi tale: "Ја́ат-lа́ўт — Вега (звѣзда)" |
| Јанр̌а́-ӈаw | ckt | proposed |  | «особо-существующая женщина» … «дѣвушка, женщина, не имѣющая мужа» | literally “a separately existing woman”; also “a girl, a woman who has no husband” | native word of the Chukchi tale: "въ букв. пер. «особо-существующая женщина»" |
| Ныта́јєӈӄен | ckt | proposed |  | Грѣхъ | “sin!”; Dawn's warning to his companion | footnote to the tale's "Грѣхъ⁴)! Худо!": "4) Ныта́јєӈӄен!" |
| јанр̌а̀-ка́lат | ckt | proposed |  | духи, говорящіе особо | “spirits that speak separately”; a shaman's spirits, mostly called up by ventriloquism | native word left in the Chukchi tale: "вѣдь ты не имѣешь јанр̌а̀-ка́lат¹)" |
| Јанр̌а̀-ка́lат | ckt | proposed |  | духи, говорящіе особо |  | "Јанр̌а̀-ка́lат собственно «духи, говорящіе особо»" |
| Ӄаӄа́ | ckt | proposed |  | Выраженіе сильнаго изумленія | “an expression of great astonishment” | exclamation in a Chukchi tale, footnoted "Выраженіе сильнаго изумленія" |
| упры́гаемъ | ru | proposed |  |  |  | a Russian word of the translation: "Не убѣгали такъ упры́гаемъ¹)!" |
| опры́гали | ru | proposed |  |  |  | a Russian word of the translation: "Не опры́гали, такъ обска́чемъ!" |
| обска́чемъ | ru | proposed |  |  |  | a Russian word of the translation: "Не опры́гали, такъ обска́чемъ!" |
| Ӄа | ckt | proposed |  |  | the cry that opens the native text footnoted where the raven offers the orphan shamanhood in a tale | the raven's song in a Chukchi tale: "Ӄа, ӄа, ӄа́! ђыні́н ђрэ́п" |
| ӄа | ckt | proposed | Ӄа |  |  | footnote to the tale's "Запѣлъ воронъ": "Ӄа, ӄа, ӄа́!" |
| ӄа́ | ckt | proposed | Ӄа |  |  | the raven's call in the Chukchi tale: "2) Ӄа, ӄа, ӄа́!" |
| ӄы̆ја́аа̂н | ckt | proposed |  |  | a word of the native text footnoted where the raven offers the orphan shamanhood in a tale | footnote giving the native words of the song: "ђыні́н ђрэ́п ӄы̆ја́аа̂н, ӄіlу́ткуі̂." |
| ӄіlу́ткуі̂ | ckt | proposed |  |  | a word of the native text footnoted where the raven offers the orphan shamanhood in a tale | footnote giving the native words of the song: "ӄы̆ја́аа̂н, ӄіlу́ткуі̂." |
| Нөта́ђты | ckt | proposed |  |  | a word of the native sentence footnoted to "Towards the land the young man sang" | footnote to the tale's "Въ сторону земли запѣлъ парень³)": "Нөта́ђты тыпэјӈэ́і̂" |
| тыпэјӈэ́і̂ | ckt | proposed |  |  | a word of the native sentence footnoted to "Towards the land the young man sang" | footnote giving the native words of the tale: "Нөта́ђты тыпэјӈэ́і̂ аачекы́јӈын." |
| аачекы́јӈын | ckt | proposed |  |  | a word of the native sentence footnoted to "Towards the land the young man sang" | footnote giving the native words of the tale: "тыпэјӈэ́і̂ аачекы́јӈын." |
| Је́ђђе-кымы́lђын | ckt | proposed |  | кишко-образный червь |  | native word footnoting the Chukchi tale: "собств. «кишко-образный червь»" |
| Мѵђ-ђытка́lын | ckt | proposed |  | многоножка |  | "Мѵђ-ђытка́lын собств. «многоножка»" |
| Ӓl-ӈэw | ckt | proposed |  | снѣгурка |  | a name given in a Chukchi tale: "Станутъ тебя звать Ӓl-ӈэw (снѣгурка)" |
| живи́ | ru | proposed |  |  |  | a Russian word of the translation: "(снѣгурка); хорошо живи́!" |
| Каlче́lђын | ckt | proposed |  | небольшой черный жучокъ съ бѣлой головой |  | native word set against the local Russian one: "небольшой черный жучокъ съ бѣлой головой" |
| Ђыто̀-каlе́lын | ckt | proposed |  | Пестробоками | "pied-sides" (printed in the instrumental plural); what one of the rivers made in a tale is speckled with | footnote to the tale's "Пестробоками²)": "2) Ђыто̀-каlе́lын." |
| Ку́уlкууl | ckt | proposed |  | деревянный дискъ | "wooden disc"; the Sun rolls it, covered in human blood, through the sleeping-room in a tale | footnote to the tale's "деревянный дискъ³)": "3) Ку́уlкууl." |
| Атѵмӈеwет̀һа́wкє̆lен | ckt | proposed |  | ругательство |  | footnote to the tale's "Пустословъ⁴)": "Атѵмӈеwет̀һа́wкє̆lен — ругательство" |
| Аттыђы́ткынте | ckt | proposed |  | Аттыђыткыновы (люди) | "the Attythytky (people)"; title of tale 86, a plural like Russian Ivanovy from the surname Ivanov | title of a Chukchi text: "Аттыђы́ткынте. Аттыђыткыновы (люди)." |
| Аттыђыткыновы | ckt | proposed |  | люди |  | the Chukchi name with a Russian plural ending: "какъ у насъ Ивановы отъ фамиліи Ивановъ" |
| Ну́тэнута | ckt | proposed | Ну́тэнут |  |  | a person of the Chukchi tale: "«У Ну́тэнута¹) дочку!»" |
| Ну́тэнутъ | ckt | proposed | Ну́тэнут |  |  | a person of the Chukchi tale: "да Ну́тэнутъ никого не при- / нимаетъ" |
| Ну́тэнутова | ckt | proposed | Ну́тэнут |  |  | a Russian possessive of the tale's name: "дошли до Ну́тэнутова шатра" |
| Ну́тэнут | ckt | proposed |  | земля, страна |  | native word in a Chukchi text: "Ну́тэнут — земля, страна" |
| Ну́тэнуту | ckt | proposed | Ну́тэнут |  |  | a person of the Chukchi tale: "Ну́тэнуту не воз- / можно вмѣшаться" |
| Ӈа́рђыненъ | ckt | proposed | Ӈа́рђынен |  |  | a being of the Chukchi tale: "Пошелъ Ӈа́рђыненъ — не могъ" |
| Аттыђы́ткыны | ckt | proposed | Аттыђы́ткынте |  |  | footnoted plural of the Chukchi tale's name: "Превратились Аттыђы́ткыны³) въ комаровъ" |
| Ті́ркіір | ckt | proposed |  | Солнце | "Sun"; one of the suitors in a tale | footnote giving the native names of the suitors: "1) Ті́ркіір, Јі́lђын, Јэ́јэӄ" |
| Јі́lђын | ckt | proposed |  | Мѣсяцъ | "Moon"; one of the suitors in a tale | footnote list in a tale "Записано отъ чукчи Чэ́ӈэ на р. Россомашьей"; the next note reads "Мѣстности на Ледовитомъ побережьѣ" |
| Јэ́јэӄ | ckt | proposed |  | Небо | "Sky"; one of the suitors in a tale | name of one of the Chukchi tale's suitors, among "Небо, Море, Разсвѣтъ, Тьма, Вселенная", left unmarked |
| А́ӈӄы | ckt | proposed |  | Море | "Sea"; one of the suitors in a tale | native name in a footnote list of the tale, beside "Мѣстности на Ледовитомъ побережьѣ у Чукотскаго Носа" |
| Ђырђо́l | ckt | proposed |  |  | a word of the sentence footnoted to "the upper vault fell down", glossed as "above is the heavenly vault (land)" | "вверху находится Небесная твердь (земля)" renders the footnoted phrase of a Chukchi tale |
| ва́lын | ckt | proposed |  |  | a word of the sentence footnoted to "the upper vault fell down", glossed as "above is the heavenly vault (land)" | footnoted phrase of the Chukchi tale, rendered "находится Небесная твердь" |
| је́кен | ckt | proposed |  |  | a word of the sentence footnoted to "the upper vault fell down", glossed as "above is the heavenly vault (land)" | footnoted phrase of the Chukchi tale: "Небесная твердь (земля)" |
| Ђырђоlа́та | ckt | proposed |  |  | a word of the native text footnoted where the wife-stealers of a tale "moved even through the heights" | native wording footnoted where the tale has "вышняя твердыня¹) упала внизъ" |
| та́а̂т | ckt | proposed |  |  | a word of the native text footnoted where the wife-stealers of a tale "moved even through the heights" | tale's native wording; the tale ends "Записано отъ чукчи Чэ́ӈэ на р. Россомашьей" |
| Ӈэ̀w-эӈэ́ӈыlын | ckt | proposed |  | Шаманка. |  | title of a Chukchi tale, "Настоящая шаманка. Единственный послѣдній сынъ хвораетъ" |
| Э́рмэчыт | ckt | proposed |  | силачи | "strong men"; the wife-stealers of a tale who are challenged to contests | footnote to the tale's "Завидую оленямъ твоимъ" |
| Ӈэ̀w-іӈыпчі́ӄ | ckt | proposed |  | женщина оборотень, духъ |  | "Записано отъ чукчи Баде на Анюйской ярмаркѣ" |
| Іӈыпчі́ӄ | ckt | proposed |  | большой дельфинъ |  | "Онъ считается оборотнемъ и волшебникомъ" |
| Јаӄӄа́ј | ckt | proposed |  |  | a word of the native sentence footnoted to "Did I come for the sake of life?" | native words footnoted to the tale's "Развѣ я для жизни пришла" |
| јађтаlе́н̀ву | ckt | proposed |  |  | a word of the native sentence footnoted to "Did I come for the sake of life?" | native wording of "Развѣ я для жизни пришла" in a Chukchi tale |
| тыје́lјӓӄ | ckt | proposed |  |  | a word of the native sentence footnoted to "Did I come for the sake of life?" | footnoted wording for "Развѣ я для жизни пришла" in a Chukchi tale |
| Јо́wка-каlа́јӈын | ckt | proposed |  | гагару-духа | "loon-spirit" (printed in the accusative); a spirit a shaman woman calls to her aid | footnoted spirit name in a tale "Записано отъ чукчи Баде на Анюйской ярмаркѣ" |
| Јырка̂́-lа̀ўl-lѵ́мӈыl | ckt | proposed |  | О женоподобномъ шаманѣ сказка | "Tale of the womanlike shaman"; title of tale 88 | title of a Chukchi tale: "О женоподобномъ шаманѣ сказка" |
| Јырка̂́-lа̀ўl | ckt | proposed | јырка̀-lа́ўl |  |  | footnote naming the tale's "Женоподобный шаманъ¹). Съ нимъ вмѣстѣ его младшій братъ" |
| Вађо́ | ckt | proposed | Wађо́ |  |  | exclamation in the Chukchi tale, followed by "Ну, пойдемъ, домъ свой покинемъ!" |
| Аӈӄа́lө-ӈа̀wан̀ | ckt | proposed |  | Жена Аӈӄа́lө | "Angqalo's wife"; title of tale 89, about a great shamaness | title of a Chukchi tale about a wife who is "великая шаманка. Днемъ и ночью стучитъ въ бубенъ" |
| Аӈӄа́lө | ckt | proposed |  |  | a man's name in a tale: husband of a great shamaness, whose daughter suitors come to win | person of the tale, "великая шаманка. Днемъ и ночью стучитъ въ бубенъ"; "Записано отъ чукчи Ваатту́wђе" |
| А́ӈӄаlө | ckt | proposed | Аӈӄа́lө |  |  | the tale's "великая шаманка. Днемъ и ночью стучитъ въ бубенъ" |
| Ыlвыlу-Кэ́lє | ckt | proposed |  |  | an iron-horned spirit (kele) in a tale that bars the path and kills those who pass | spirit in the Chukchi tale: "Поперекъ дороги стоитъ" |
| Нымту́мђыт | ckt | proposed |  | зависимые сосѣди |  | "Нымту́мђыт — зависимые сосѣди" |
| Јэјэ́мђун | ckt | proposed |  |  | a man's name: the young hero of a tale who goes to woo Angqalo's daughter | hero of the tale "Записано отъ чукчи Ваатту́wђе на р. Омолонѣ" |
| аа́чэк | ckt | proposed | аа́чек |  |  | native word in the Chukchi tale at "молодой аа́чэк¹): «Я пойду" |
| Јэјэ́мђуна | ckt | proposed | Јэјэ́мђун |  |  | the tale's hero, "Записано отъ чукчи Ваатту́wђе на р. Омолонѣ" |
| Ыlвыlу́-Кэ́lє | ckt | proposed | Ыlвыlу-Кэ́lє |  |  | spirit in the tale of hero and "жены Аӈӄа́lө", "Выстрѣлилъ изъ лука, попалъ въ глазъ" |
| Ӄа́ӄа | ckt | proposed |  |  | an exclamation in a tale, greeting the guest who appears at the entrance | exclamation in the Chukchi tale's dialogue, "Выглянула изъ полога, гость у входа" |
| Катта́м | ckt | proposed |  |  | the first word of the oath Катта́м ме́ркычђіін | interjection in the speech of Chukchi tales, after "Ничего, только посмотрѣлъ, какъ я проходилъ мимо." |
| ме́ркычђіін | ckt | proposed | меркычі́рђын |  |  | footnoted with the word before it in a tale "отъ чукчи Ваатту́wђе"; the note reads "Ругательство." |
| Чэк-а́lва-ва́lађ | ckt | proposed |  | «весьма странно!» … «ахъ, чортъ возьми!» | literally "very strange!", equal to Russian "ah, devil take it!"; an exclamation in a tale | "равносильно нашему «ахъ, / чортъ возьми!»" says the footnote on this exclamation in a Chukchi tale |
| Тытэ́ӈэт | ckt | proposed |  |  | a word of the exclamation Тытэ́ӈэт вэ́рін, footnoted as expressing surprise, like Russian "well, what a marvel!" | "Выраженіе удивленія, равносильно нашему" |
| вэ́рін | ckt | proposed |  |  | a word of the exclamation Тытэ́ӈэт вэ́рін, footnoted as expressing surprise, like Russian "well, what a marvel!" | footnoted with the word before it: "Выраженіе удивленія, равносильно нашему «вотъ такъ, диво!»" |
| Ӄаре́м | ckt | proposed |  | не дамъ! | "I won't give it!"; an exclamation expressing refusal | "Выражаетъ отказъ; равносильно русскому «не дамъ!»", in a Chukchi tale's speech |
| тот-төмwатађне́пу | ckt | proposed |  | отъ начала перваго созданія | "from the beginning of the first creation"; the native words for "from the beginning of the ages" in a tale | "буквально «отъ начала перваго созданія»", native wording of a Chukchi tale |
| Ђэ́ічэмэ | ckt | proposed |  |  | first word of the Chukchi title of a tale headed in Russian as "the two with the cousin" | title of a Chukchi tale, "Двое съ двоюроднымъ братомъ, одна сестра" |
| вэ́эмін | ckt | proposed |  |  | in the footnoted Chukchi phrase вэ́эмін е́тын, given for the tale's "river master" | footnoted native words where the tale has "схватилъ его плотно" |
| а́lва-ва́lын | ckt | proposed |  |  |  | exclamation in the tale's speech, footnoted "Какъ это странно!" |
| ты́нмај | ckt | proposed |  | груда оленьихъ роговъ, оставленныхъ на могилѣ |  | "груда оленьихъ роговъ, оставленныхъ на могилѣ" |
| Тођо́ | ckt | proposed |  |  | a herding shout in a tale, followed by "drive!": at it the sticks and branches serving as herdsmen rise and drive the herd home | herding call in a tale "отъ чукчанки Кутјэ́ўт", "Опять онъ закричалъ" |
| А́пӄаlы-ја́јвалӄај | ckt | proposed |  | Приморскій сиротка. |  | title of a Chukchi tale, "Сиротка, мачихой только собачьимъ пометомъ питаемый" |
| мынмара́wмык | ckt | proposed |  | давайте драться! |  | "составляетъ формулу предложенія" |
| ӄӓlэ́lвын | ckt | proposed |  |  | in a footnoted Chukchi sentence behind the tale's "his former inner self vanished and became as if another's" | footnoted native sentence of a tale "Записано отъ чукчанки Кутјэ́ўт на р. Молондѣ" |
| нэ́lјі | ckt | proposed |  |  | closes footnoted Chukchi wording behind the tales' "became as if another's" and "became a wanderer among people" | native wording footnoted to tales "Записано отъ чукчанки Кутјэ́ўт" |
| тумукэ́ну | ckt | proposed |  |  | in a footnoted Chukchi sentence behind the tale's "his former inner self vanished and became as if another's" | footnoted native sentence of a tale "отъ чукчанки Кутјэ́ўт на р. Молондѣ" |
| Ванкаре́маlын | ckt | proposed |  | Житель Ванкарема. |  | title of a Chukchi tale, "Жилъ богатый стадовладѣлецъ" |
| мі́ӈкрі | ckt | proposed |  |  | in a footnoted Chukchi question behind "let us see how the guest will shamanize" | footnoted native question in a tale "Записано отъ чукчанки Кутјэ́ўт" |
| рэ́мкыlын | ckt | proposed |  |  | in a footnoted Chukchi question behind "let us see how the guest will shamanize" | footnoted native question where the tale has "Посмотримъ, какъ будетъ шама-" |
| рэмӈі́ӓ̂ | ckt | proposed |  |  | in a footnoted Chukchi question behind "let us see how the guest will shamanize" | footnoted native question in a tale "Записано отъ чукчанки Кутјэ́ўт" |
| јанр̌а̀-ӄоlе́ӄоl | ckt | proposed |  | голоса духовъ, вызываемыхъ чревовѣщаніемъ |  | "голоса духовъ, вызываемыхъ чревовѣщаніемъ" |
| тѵмӈѐ-lајwуlу | ckt | proposed |  |  | in the footnoted phrase тѵмӈѐ-lајwуlу нэ́lјі, behind the tale's "she became a wanderer among people" | footnoted native wording of a tale "Записано отъ чукчанки Кутјэ́ўт" |
| Ӈэ́ўндуlын | ckt | proposed |  | Сватающійся |  | title of a Chukchi tale, "Сирота только съ сестрой" |
| јырка̂́-lа́ўl | ckt | proposed | јырка̀-lа́ўl |  |  | native word footnoted to "Наконецъ одинъ Женоподобный¹) изъ Ванкарэма говоритъ" |
| ђаlђа-пкѐт-та́ђын | ckt | proposed |  | рубежъ, достигаемый птицами |  | "рубежъ, достигаемый птицами" |
| туðэ́кыlђын | ckt | proposed |  | зуйка | "plover" (printed in the genitive); the bird whose cry is imitated in a tale | "Звукоподраженіе крику зуйка", the bird's native name in a Chukchi tale |
| пенака́lђын | ckt | proposed |  | длинная красная кисть |  | "длинная красная кисть изъ лоскутковъ крошенаго мѣха" |
| у́lвыlу | ckt | proposed |  |  | in the footnoted phrase у́lвыlу нэ́lјі̂, behind the tale's "took up a stance" before wrestling | native wording footnoted beside "Борьба обыкновенно слѣдуетъ непосредственно за бѣгомъ" |
| нэ́lјі̂ | ckt | proposed | нэ́lјі |  |  | footnoted native wording in a Chukchi tale of wrestling: "Борьба обыкновенно слѣдуетъ непосредственно за бѣгомъ" |
| аре́на | ckt | proposed |  | тормазъ |  | "тормазъ, у русскихъ «приколъ»", the Russian word set against it |
| а́ј | ckt | proposed |  |  |  | native words of the Chukchi tale at "отскочилъ а́ј ваlкоl²)" |
| ваlкоl | ckt | proposed |  | Темянная кость вмѣстѣ съ рогами | "the parietal bone together with the antlers"; what flies off when an arrow splits a reindeer's skull | native word footnoted "Темянная кость вмѣстѣ съ рогами" |
| ја́нр̌а-ђака́ӈыlыт | ckt | proposed |  | люди, ѣдущіе отдѣльно отъ кочеваго поѣзда во время |  | "люди, ѣдущіе отдѣльно отъ кочеваго поѣзда" |
| појђыlа́аркын | ckt | proposed |  | фехтуетъ копьемъ |  | "појђыlа́аркын — фехтуетъ копьемъ" |
| Ђо-ђо́ | ckt | proposed |  |  | the shout of the Tangi as they surround an old man from all sides | shout in a Chukchi tale: "Окружили его со всѣхъ сторонъ" |
| Lы́мыlы-lѵ́мӈыl | ckt | proposed |  | О двоеженцѣ сказка | "tale of the man with two wives"; the title of a tale | title of Chukchi tales: "О двоеженцѣ сказка" |
| Кэмlі́lун | ckt | proposed |  | женская верхняя одежда | "women's outer garment", trimmed at the waist with long narrow leather strips and tassels | "женская верхняя одежда обшивается у пояса" |
| Јіlэ́іl | ckt | proposed |  | евражка, полевое животное |  | "евражка, полевое животное Spermophylus Eversmanni" |
| Енмыта́а-ӈа́w | ckt | proposed |  | Горное эхо женщина | "Mountain-Echo woman"; a woman a husband marries in a tale, and the tale's title | title of a Chukchi tale: "Горное эхо женщина" |
| Енмыта́а-ӈа̀w | ckt | proposed | Енмыта́а-ӈа́w |  |  | footnote naming the tale's "Горное эхо женщина" |
| Ӄыніwкучі́wкутык | ckt | proposed |  | напойте медвѣдя | "give the bear a drink!"; custom requires pouring warm water on the head of every large game animal brought home | "Обычай требуетъ возліянія теплой воды на голову", footnoted to a Chukchi tale |
| а́чеӄ | ckt | proposed |  | порода морской утки |  | "утка — а́чеӄ у русскихъ колымчанъ", the Russians call it otherwise |
| Аӈка́ырђын | ckt | proposed |  |  | in the footnoted phrase Аӈка́ырђын ым ђі́тэк, behind the tale's "to look at them was a rejection", said of two calves whose flanks were rubbed bare by the harness | footnoted native phrase in a tale "Записано отъ чукчанки Па́ркаl на р. Молондѣ" |
| ђі́тэк | ckt | proposed |  |  | in the footnoted phrase Аӈка́ырђын ым ђі́тэк, behind the tale's "to look at them was a rejection", said of two calves whose flanks were rubbed bare by the harness | footnoted native phrase of a tale "отъ чукчанки Па́ркаl на р. Молондѣ" |
| А́јђынто-lѵ́мӈыl | ckt | proposed |  | Объ А́йђынто сказка | "tale about А́йђынто"; the title of a tale | title of a Chukchi tale: "Объ А́йђынто сказка" |
| А́йђынто | ckt | proposed |  |  | a man's name: the hero of a tale, a Vankarem man whose wife and children are carried off | hero of the tale: "Ванкарэмскій житель А́йђынто каждый день ходитъ по морю" |
| Ычвэтэ́јкын | ckt | proposed |  | внуковъ дикаго быка | "grandsons of a wild buck"; reindeer of the second generation of such mixed stock, counted better than the first | footnoted "Второе поколѣніе такого смъшаннаго потомства" |
| Ђо | ckt | proposed |  |  | an exclamation in the dialogue of tales, as on greeting a guest | interjection in the dialogue of Chukchi tales, "Тюленя, тюленя добылъ!" |
| Ђууу́к | ckt | proposed |  |  | an exclamation on hearing that a head was not cut off | exclamation in the Chukchi tale: "Зачѣмъ не отрубилъ эту голову?" |
| Рі́lэ-кэlэ́тӓ | ckt | proposed |  |  | in the footnoted Chukchi form of address Рі́lэ-кэlэ́тӓ ӈаwе́ткајо, behind "one whose wife was taken by a winged Ke'le" | footnoted form of address at the tale speech "Зачѣмъ не отрубилъ эту голову?"; the note calls it a word of address |
| ӈаwе́ткајо | ckt | proposed |  |  | in the footnoted Chukchi form of address Рі́lэ-кэlэ́тӓ ӈаwе́ткајо, behind "one whose wife was taken by a winged Ke'le" | footnoted to a Chukchi tale at "Зачѣмъ не отрубилъ эту голову?" |
| А́јђынтонте | ckt | proposed |  | А́йђынтовы вродѣ нашихъ фамилій | "the А́йђынтоs", properly; something like our surnames | "вродѣ нашихъ фамилій" says the footnote on this form of the hero's name |
| А́йђынтовы | ckt | proposed | А́йђынто |  |  | Russian plural of the Chukchi hero's name: "вродѣ нашихъ фамилій" |
| А́мђынто | ckt | proposed | А́йђынто |  |  | the tale's hero as printed: "Помчался А́мђынто. Доѣхалъ до селенія" |
| Кэўтэ́ђын | ckt | proposed |  |  | a man's name: a one-eyed Chukchee teller of tales, recorded at Pokhodsk village and Nizhne-Kolymsk | teller's name: "Записано отъ чукчи кривого" |
| У́јwэl-ынпыӈэ́wӄӓј | ckt | proposed |  | Старушка съ порчею. |  | title of a Chukchi tale, "Былъ человѣкъ съ младшимъ братомъ" |
| Кӓрӓ́wђэlэн | ckt | proposed |  |  | a peninsula land by the sea opposite many islands, and what a man from it calls himself, in a tale | land in a tale "отъ чукчи кривого Кэўтэ́ђын’а": "Живетъ на полуостровѣ, на землѣ" |
| Ӈэўмі́ріт | ckt | proposed |  | сватья | "in-law woman"; here an old woman who urges her niece to bewitch a wife | footnoted native word for the tale's "У матери есть сватья¹) старуха" |
| Wутэ́l | ckt | proposed |  | собачье имя |  | "Wутэ́l — собачье имя" |
| Ва́ырђын | ckt | proposed |  | собств. бытіе; также свойство, сила. |  | "Ва́ырђын — собств. бытіе" |
| Іӈыпчі́ӄ-јырка̂́-lа̀уl | ckt | proposed |  | Морского Оборотня шамана | "the Sea Shape-shifter shaman"; compounded with the name of a dolphin-like sea monster said to hunt lone seafarers | "По повѣрью чукочъ эти чудовища лѣтомъ подстерегаютъ одинокихъ мореходовъ" |
| і́ӈыпчіӄ | ckt | proposed |  | морское чудовище, похожее на дельфина. |  | "По повѣрью чукочъ эти чудовища" |
| Јырка̂́-lа̀уl | ckt | proposed | јырка̀-lа́ўl | женоподобный |  | "Имъ приписывается великая шаманская сила" |
| Пе́рка-ӈа̀ђ-е́тын | ckt | proposed |  | Каменный Хозяинъ | "Stone Master"; a powerful being living in a distant rock pillar | footnoted native name where the Chukchi tale has "есть Каменный Хозяинъ⁵), поди, его позови" |
| Ӄупӄӓ́тјӓ̂т | ckt | proposed |  | изсохли |  | "также «умерли съ голода»" |
| Ђа́тте | ckt | proposed |  | «га́тка» … чукотское тесло, употребляемое вмѣсто топора | "gatka", a Chukchee adze used instead of an axe | "чукотское тесло, употребляемое вмѣсто топора" |
| Эу́јђын | ckt | proposed |  | стрѣла |  | "стрѣла, узкій пологій постепенно понижающійся отрогъ горной" |
| Атта́w | ckt | proposed |  | ну его! Богъ съ нимъ! |  | "«Атта́w²)!» Немного спустя"; footnote "Атта́w — ну его! Богъ съ нимъ!"; tale "Записано отъ чукчи Айвана" |
| Ја́јђоl | ckt | proposed |  | Лисица | "fox"; taken from the pairing in a tale's title, translated "The fox and the dog" | title "Ја́јђоl є́ррі а̂́ттычһын. Лисица и собака." of a tale "Записано отъ чукчанки Кутјэ́ўт" |
| а̂́ттычһын | ckt | proposed |  | собака … Песъ | "dog"; in the titles of the tales of the fox and the dog and of the dog who goes courting | title "а̂́ттычһын. Лисица и собака." of a tale "Записано отъ чукчанки Кутјэ́ўт" |
| Ра́lе-ра́чвѵӈкы | ckt | proposed |  | На состязаніи скользящихъ внизъ | "At the contest of those sliding down"; the title of a tale | title "Ра́lе-ра́чвѵӈкы. На состязаніи скользящихъ внизъ." of a tale "Записано отъ чукчанки Кутјэ́ўт" |
| Ку́ркыль | ckt | proposed |  | воронъ | "raven"; the Raven as a character in tales | "говоритъ Ку́р- / кыль (воронъ)" in a tale "Записано отъ чукчанки Кутјэ́ўт" |
| Я́якъ | ckt | proposed |  |  | a character in a tale who slides down a hill into a lake after the raven, at the wolf's urging, and floats | "Покатился Я́якъ, по водѣ поплылъ." in a tale "Записано отъ чукчанки Кутјэ́ўт" |
| Э-э-э́ | ckt | proposed |  |  | an exclamation: the wolf's answer before he gives in and slides down the hill | exclamation in a Chukchi tale: "«Но вѣдь мы не утонули»... — «Э-э-э́!»"; "Записано отъ чукчанки Кутјэ́ўт" |
| Ріӄу́ӄін-lѵ́мӈыl | ckt | proposed |  | Лисья сказка |  | title "Ріӄу́ӄін-lѵ́мӈыl. Лисья сказка." of a tale "Записано отъ чукчи Рэ́мкыlын’а" |
| Lѵ́мӈыl-тађне́пу | ckt | proposed |  | Въ сказочныя времена | "in tale times"; footnoted to the opening of a fox tale | footnote "Lѵ́мӈыl-тађне́пу." to the Chukchi tale "Въ сказочныя времена¹) была лисица человѣкомъ" |
| Ты́мкыlђы-lэ́ўт | ckt | proposed |  | имя, придаваемое человѣку въ сказкахъ о животныхъ |  | "имя, придаваемое человѣку въ сказкахъ о животныхъ" |
| Ӄа́јӈы-lѵ́мӈыl | ckt | proposed |  | О медвѣдѣ сказка |  | title "Ӄа́јӈы-lѵ́мӈыl. О медвѣдѣ сказка." of a tale "Записано отъ чукчи Ӈыро́н’а" |
| Ђыч | ckt | proposed |  | Междометіе … обычныя отвѣтныя восклицанія слушателей шамана | "interjection"; one of the usual responses called out by a shaman's listeners | exclamation in the Chukchi texts; "составляютъ обычныя отвѣтныя восклицанія / слушателей шамана" |
| Ӈыро́н | ckt | proposed | Ӈы̆ро́н |  |  | "Записано отъ чукчи Ӈыро́н’а на урочищѣ Акона́јке." |
| Ма̀јӈ-амчечока̀-lѵ́мӈыl | ckt | proposed |  | Сказка о большомъ горностаѣ |  | title "Ма̀јӈ-амчечока̀-lѵ́мӈыl. Сказка о большомъ горностаѣ." of a tale "Записано отъ чукчи Ђа́ðє" |
| Уэ́lэн | ckt | proposed |  |  | a village on the seashore at Bering Strait, where a giant ermine of a Chukchi tale eats the people | place in a tale "Записано отъ чукчи Ђа́ðє": "въ землѣ Уэ́lэн¹) большой горностай" |
| А̂́ттычһын | ckt | proposed |  | Песъ | "dog"; in the tale title «Песъ сватающійся» (“the dog who goes courting”) | title "А̂́ттычһын ӈаwты́ӈыlын. Песъ сватающійся." of a Chukchi tale "Записано отъ чукчанки Парка" |
| ӈаwты́ӈыlын | ckt | proposed |  | сватающійся | "courting, going to woo a wife"; in the tale title «Песъ сватающійся» | title "ӈаwты́ӈыlын. Песъ сватающійся." of a Chukchi tale "Записано отъ чукчанки Парка" |
| Ку́ркыlін | ckt | proposed |  | Куркыля | "Kurkyl's", of the Raven; in the tale title «Куркыля сынъ» (“Kurkyl's son”) | title "Ку́ркыlін э́кык. Куркыля сынъ." of a tale "Записано отъ чукчанки Кутјэ́ўт" |
| Мы́тыӈэ | ckt | proposed |  |  | a woman's name: the wife of Kurkyl (Raven) in a Chukchi tale | "сказалъ женѣ (по имени Мы́тыӈэ)" in a tale "Записано отъ чукчанки Кутјэ́ўт" |
| Мыты́ӈ | ckt | proposed | Мы́тыӈэ |  |  | "тебѣ ребенокъ, Мыты́ӈ!" in a tale "Записано отъ чукчанки Кутјэ́ўт" |
| Ку́ркылемъ | ckt | proposed | Ку́ркыль |  |  | the raven's name with a Russian ending: "а посланный Ку́ркылемъ сынъ" |
| о́ставки | ru | proposed |  |  |  | Russian word in the narrative, not a native form: "изъ о́ставки достаньте и постелите" |
| Етынва́тынвө | ckt | proposed |  |  | first word of «Етынва́тынвө тыјэ́тјӓ̂ӄ», the footnoted original of «Я пришелъ для хозяйственной жизни» (“I have come for a householder's life”), said by a suitor | footnote "Етынва́тынвө тыјэ́тјӓ̂ӄ." giving the original of the Chukchi tale's "«Пустомысленный ты!" |
| тыјэ́тјӓ̂ӄ | ckt | proposed | Тыјэ́тјӓ̂ӄ |  |  | footnote "Етынва́тынвө тыјэ́тјӓ̂ӄ." giving the original of the Chukchi tale's "«Пустомысленный ты!" |
| Ӈа́ўl | ckt | proposed |  | Дѣвка | "girl!"; a girl's call to another girl when a suitor comes in | footnote "Ӈа́ўl! Ӈэ́мкыlын!" giving the original of the Chukchi tale's "«Дѣвка! Вотъ гость³)!»" |
| Ӈэ́мкыlын | ckt | proposed |  | Вотъ гость | "here is a guest"; said by a girl when a suitor comes in | footnote "Ӈа́ўl! Ӈэ́мкыlын!" giving the original of the Chukchi tale's "«Дѣвка! Вотъ гость³)!»" |
| Wыјоткыӈа́ўlы-lѵ́мӈыl | ckt | proposed |  | О пращникѣ сказка |  | title "Wыјоткыӈа́ўlы-lѵ́мӈыl. О пращникѣ сказка." of a tale "Записано отъ чукчи Ајӈан̀ва́т’а" |
| ме́ркычірђын | ckt | proposed | меркычі́рђын |  |  | in a tale "Записано отъ чукчи Ајӈан̀ва́т’а": "Катта́м ме́ркычірђын³)!"; footnote "Ругательство." |
| Рӓ̂́нут-ым | ckt | proposed |  | Что-же … обычное восклицаніе для перехода къ новому предмету | "Well then ..."; the usual exclamation for passing to a new subject, a stock insert in tales | "обычное восклицаніе для перехода къ новому предмету" in the Chukchi tales |
| Wотӄаӈа́чһын | ckt | proposed |  |  | first word of «Wотӄаӈа́чһын ракечһа́тје̂?», rendered literally «что затѣялъ этотъ (недостойный)?» (“what has this (worthless one) got up to?”) | footnote "Wотӄаӈа́чһын ракечһа́тје̂? Буквально: «что затѣялъ этотъ" to a Chukchi tale |
| ракечһа́тје̂ | ckt | proposed |  |  | second word of «Wотӄаӈа́чһын ракечһа́тје̂?», rendered literally «что затѣялъ этотъ (недостойный)?» (“what has this (worthless one) got up to?”) | footnote "Wотӄаӈа́чһын ракечһа́тје̂? Буквально: «что затѣялъ этотъ" to a Chukchi tale |
| Рӓ̂́нут | ckt | proposed | Рӓ̂́нут-ым |  |  | "Рӓ̂́нут-ым — обычное восклицаніе для перехода къ новому предмету" |
| Аӈӄа́lын | ckt | proposed |  | Морской | "the Maritime one, man of the sea"; what a speaker in a Chukchi tale is called | footnote giving the original of the name in "Говоритъ Морской¹): «А что" in a Chukchi tale |
| Ваlвы́јӈын | ckt | proposed | ваlвы́јӈын |  |  | title "Ваlвы́јӈын є́ррі те́lмычһын ђэӈэwту́мђӓ." of a tale "Записано отъ чукчи Чэ́ӈэ" |
| те́lмычһын | ckt | proposed |  | Орелъ | "Eagle"; in the title of the tale of Raven and Eagle in group marriage | title "те́lмычһын ђэӈэwту́мђӓ. Воронъ и Орелъ" of a tale "Записано отъ чукчи Чэ́ӈэ" |
| Каӈа́јоlђын | ckt | proposed |  | небольшая морская рыба (бычокъ) |  | "Каӈа́јоlђын — небольшая морская рыба (бычокъ)" in the Chukchi tales |
| Пе́рка-lа̀ўl-ӈа́ђчыӈын | ckt | proposed |  | каменными людьми | "stone people" (the Russian is in the instrumental case): the men of stone on a crag beyond the sea in a Chukchi tale | footnote "Пе́рка-lа̀ўl-ӈа́ђчыӈын." to the Chukchi tale "Втроемъ они улетѣли: Воронъ" |
| Ђаlђа́-ӈа̀w-lѵ́мӈыl | ckt | proposed |  | О птичьей женщинѣ сказка |  | title "Ђаlђа́-ӈа̀w-lѵ́мӈыl. О птичьей женщинѣ сказка." of a tale "Записано отъ чукчи Ка́ўно" |
| wђок | ckt | proposed |  |  | the call that steers a magic boat of a Chukchi tale to the right | call to the boat in a tale "Записано отъ чукчи Ка́ўно": "скажи судну изъ воды: ‚wђок! wђок!‘" |
| ђок | ckt | proposed |  |  | the call that steers a magic boat of a Chukchi tale to the left | call to the boat in a tale "Записано отъ чукчи Ка́ўно": "скажешь: ‚ђок! ђок!‘ лѣвой" |
| кээ́ | ckt | proposed |  |  | the call that brings a magic boat of a Chukchi tale in to the shore | call to the boat in a tale "Записано отъ чукчи Ка́ўно": "захочешь пристать, скажи: ‚кээ́!‘" |
| Мы́с̧ӄӓмыс̧ | ckt | proposed |  | низкая ровная гряда |  | footnote to the Chukchi tales: "Мы́с̧ӄӓмыс̧, у русскихъ «ѣдома» — низкая ровная гряда" |
| Ајӄан̀ва́т | ckt | proposed | Ајӈан̀ва́т |  |  | "Записано отъ чукчи Ајӄан̀ва́т’а въ Нижнеколымскѣ." |
| Lэwlэ́wу | ckt | proposed |  |  | first word of the tale title «Lэwlэ́wу lы́нјо», rendered as a whole by «Обиженный» (“the wronged one”) | title "Lэwlэ́wу lы́нјо. Обиженный." of a Chukchi tale, with "Записано отъ чукчи А́йван’а" |
| lы́нјо | ckt | proposed |  |  | second word of the tale title «Lэwlэ́wу lы́нјо», rendered as a whole by «Обиженный» (“the wronged one”) | title "lы́нјо. Обиженный." of a Chukchi tale, with "Записано отъ чукчи А́йван’а" |
| А́йван | ckt | proposed |  |  | a man's name: a Chukchee from whom the author recorded tales at Akonaika | "Записано отъ чукчи А́йван’а на урочищѣ Акона́јке" |
| А́йвана | ckt | proposed | А́йван |  |  | the teller's name with its Russian genitive set on without the apostrophe: "Записано отъ чукчи А́йвана на урочищѣ Акона́јке въ 1896 г." (1-331); the accent the editor's reading of the scan, 2026-12-25 |
| Ра̂́w-lѵ́мӈыl | ckt | proposed |  | Старая дѣвка | "Old maid"; the title of a Chukchi tale | title "Ра̂́w-lѵ́мӈыl. / Старая дѣвка." of a tale "Записано отъ чукчанки Кутјэ́ўт" |
| ӄатаја́lђын | ckt | proposed |  | Маленькая бѣлая птичка | "a little white bird"; very swift in flight, it races a boat in a Chukchi tale | "Маленькая бѣлая птичка / ӄатаја́lђын" in a tale "Записано отъ чукчанки Кутјэ́ўт" |
| ку́уlкууl | ckt | proposed | Ку́уlкууl |  |  | footnote "ку́уlкууl." to the Chukchi tale "Жена внесла катокъ¹)" |
| ђы́lђы-тке́ркын | ckt | proposed |  | пахнетъ ея кожей | "smells of her skin"; said of a woman's undergarment | footnote "ђы́lђы-тке́ркын." giving the original of "ибо пахнетъ ея кожей²)" in the Chukchi tale |
| ча́шу | ru | proposed |  |  |  | Russian word with a stress mark: "«Положи меня въ ча́шу съ / водою!»" |
| Меlота́чһын | ckt | proposed |  | Заяцъ | "Hare"; in the tale title «Заяцъ богатырь» (“the Hare hero”) | title "Меlота́чһын арма́чычһын. Заяцъ богатырь." of a Chukchi tale |
| арма́чычһын | ckt | proposed |  | богатырь | "hero, mighty man"; in the tale title «Заяцъ богатырь» (“the Hare hero”) | title "арма́чычһын. Заяцъ богатырь." of a Chukchi tale |
| Јоӈа́і | ckt | proposed | јоӈа́і |  |  | refrain of the singing girl in a Chukchi tale: "«Јоӈа́і, јоӈа́і, јоӈа́і!» Прямо за море" |
| јоӈа́і | ckt | proposed |  |  | the refrain a girl sings over and over, very badly, inside a walrus that is crossing the sea | refrain of the singing girl in a Chukchi tale: "«Јоӈа́і, јоӈа́і, јоӈа́і!» Прямо за море" |
| ветчо́ўт | ckt | proposed |  | Съѣдобное растеніе | "an edible plant"; its leaves are gathered, identified after Kjellman as Oxyria digyna | plant in a Chukchi tale: "На яру нарвала листьевъ ветчо́ўт¹)"; footnote "Съѣдобное растеніе" |
| Ођо | ckt | proposed |  |  | the exclamation of a shaman girl of a Chukchi tale on finding the people assembled | exclamation in a Chukchi tale: "«Ођо, пришелъ на- / родъ!»" |
| Ӈа̀w-о́мӄы-lѵ́мӈыl | ckt | proposed |  | О бѣлой медвѣдицѣ сказка |  | title "Ӈа̀w-о́мӄы-lѵ́мӈыl. О бѣлой медвѣдицѣ сказка." of a tale "Записано отъ чукчи Ајӈанва́т’а" |
| нэ́lјӓ̂т | ckt | proposed |  |  | second word of «у́јӈӓ нэ́lјӓ̂т», the footnoted original of «сошли на нѣтъ» (“came to nothing”), said of iron knives all used up | footnote "у́јӈӓ нэ́lјӓ̂т." to the Chukchi tale "другіе-же ѣдятъ только мясо" |
| аа́чек | ckt | proposed |  | Молодой человѣкъ … Парень | "a young man", "lad" | footnotes to Chukchi texts: "шаманъ Арынпелау, молодой аа́чек⁴)"; "Молодой человѣкъ." |
| ынпыӈаwӄа́ђчыӈын | ckt | proposed |  | Старушенція | "the old crone"; a scornful or augmentative "old woman", who scolds her daughter-in-law | "Старушенція (ынпыӈаwӄа́ђчыӈын) постоянно бранится" in a tale "Записано отъ чукчи Ајӈанва́т’а" |
| Амамко̀т-lѵ́мӈыl | ckt | proposed |  | Объ Эмэмку́тѣ сказка |  | title "Амамко̀т-lѵ́мӈыl. Объ Эмэмку́тѣ сказка." of a tale "Записано отъ чукчанки Кутјэ́ўт" |
| Эмэмку́тѣ | ckt | proposed | Эмэмку́тъ |  |  | name with a Russian ending: "Объ Эмэмку́тѣ сказка." in a tale "Записано отъ чукчанки Кутјэ́ўт" |
| Эмэмку́та | ckt | proposed | Эмэмку́тъ |  |  | "У Эмэмку́та много родственниковъ" in a tale "Записано отъ чукчанки Кутјэ́ўт" |
| райа́ | ckt | proposed |  |  | the sound of a ptarmigan wife fluttering away in a Chukchi tale | sound of a bird flitting off, in a Chukchi tale: "другая вспорхнула — / райа́!" |
| Эмэмку́това | ckt | proposed | Эмэмку́тъ |  |  | name with a Russian ending, in a Chukchi tale: "«Я Эмэмку́това жена." |
| Эмэмку́тъ | ckt | proposed |  |  | a man's name: the hero of a Chukchi tale, a shaman whose two wives are a ptarmigan and a ground squirrel | "«Эмэмку́тъ придетъ, спроситъ" in a tale "Записано отъ чукчи Ӈыро́н’а" |
| Мӈі́кін | ckt | proposed |  | О служеніи (обрядовомъ) |  | title "Мӈі́кін. О служеніи (обрядовомъ)." of a tale "Записано отъ чукчи Ӈыро́н’а" |
| Ја́јаӄ | ckt | proposed |  | Большая чайка | "Big Gull"; an unlucky fisher of a Chukchi tale, whose wife is Fox | "Большая чайка (Ја́јаӄ); жена его Лисица" in a tale "Записано отъ чукчи Ӈыро́н’а" |
| Рэ́ўмрэў-ӈэ́ўт | ckt | proposed |  | куропаточья женщина | "Ptarmigan-woman"; one of the two wives in a Chukchi tale | footnote "Рэ́ўмрэў-ӈэ́ўт." to the Chukchi tale "Зашаманилъ Воронъ, запѣлъ" |
| Ӄаја́ӄан | ckt | proposed |  | Еще немного | "a little more!"; the Fox's cry during a rite, in a very hoarse voice | the fox's cry in a Chukchi tale: "«Ӄаја́ӄан! Ӄаја́ӄан! Ӄаја́ӄан¹)!»" |
| э́пlӓӄӓт | ckt | proposed |  | Орудіе, состоящее изъ связки ремешковъ съ роговыми шариками на концахъ | "an implement made of a bunch of thongs with horn balls at the ends"; thrown to catch birds, like the American bola | bird-catching weapon in a Chukchi tale: "сдѣлали э́пlӓӄӓт⁴) на этихъ птицъ" |
| а́те | ckt | proposed |  | тятя | "daddy", in a child's cry in a tale, "Oh, daddy is laughing!" | footnote "а́те." giving the original of the Chukchi tale's "«О, тятя²) / смѣется!»" |
| Мыпупуwпрэрэму́ӓ̂ӄ | ckt | proposed |  | Сдѣлаю саламату съ кореньями | "I will make salamata (a porridge) with roots", said by the Raven in a tale | footnote "Мыпупуwпрэрэму́ӓ̂ӄ!" giving the original of "Сдѣлаю саламату съ кореньями³)!" in a Chukchi tale |
| Ђо-о | ckt | proposed |  |  | a cry in a tale, raised as a plucked ptarmigan flutters about the sleeping-room and the Raven, shamming death, flees | cry in a Chukchi tale: "«Ђо-о! Пээ, пээ! Кабэ́у!" |
| Кабэ́у | ckt | proposed |  |  | an onomatopoeic cry in a tale, raised as a plucked ptarmigan flutters about the sleeping-room | cry in a Chukchi tale: "Пээ, пээ! Кабэ́у! Кабэ́у³)!"; footnote "Звукоподражаніе." |
| Јэ́п | ckt | proposed |  |  | a word of the Chukchi original of a tale's line "Take the live one to the husband, the dead father, the root-salamata man"; not glossed word by word | footnote giving in the original the words of the Chukchi tale "«Живую отнесите мужу, отцу покойному" |
| јэђтэ́тэ̂н | ckt | proposed |  |  | a word of the Chukchi original of a tale's line "Take the live one to the husband, the dead father, the root-salamata man"; not glossed word by word | footnote giving in the original the words of the Chukchi tale "«Живую отнесите мужу, отцу покойному" |
| ӄӓнlэтэ́тјыткы | ckt | proposed |  |  | a word of the Chukchi original of a tale's line "Take the live one to the husband, the dead father, the root-salamata man"; not glossed word by word | footnote giving in the original the words of the Chukchi tale "«Живую отнесите мужу, отцу покойному" |
| уwӓӄөче́ђты | ckt | proposed |  |  | a word of the Chukchi original of a tale's line "Take the live one to the husband, the dead father, the root-salamata man"; not glossed word by word | footnote giving in the original the words of the Chukchi tale "«Живую отнесите мужу, отцу покойному" |
| єłыђэ́ты | ckt | proposed |  |  | a word of the Chukchi original of a tale's line "Take the live one to the husband, the dead father, the root-salamata man"; not glossed word by word | footnote giving in the original the words of the Chukchi tale "«Живую отнесите мужу, отцу покойному" |
| папааlе́ты | ckt | proposed |  |  | a word of the Chukchi original of a tale's line "Take the live one to the husband, the dead father, the root-salamata man"; not glossed word by word | footnote giving in the original the words of the Chukchi tale "«Живую отнесите мужу, отцу покойному" |
| та-пөпө | ckt | proposed |  |  |  | footnote giving in the original the words of the Chukchi tale "«Живую отнесите мужу, отцу покойному" |
| прарамы́ӈыlеты | ckt | proposed |  |  |  | footnote giving in the original the words of the Chukchi tale "«Живую отнесите мужу, отцу покойному" |
| Ђі | ckt | proposed | ђі |  |  | the raven's exclamation in a Chukchi tale: "«Ђі, ђі, ђі, ђі! Ка- / жется" |
| ђі | ckt | proposed |  |  | the Raven's exclamation on coming home with food, in a tale | the raven's exclamation in a Chukchi tale: "«Ђі, ђі, ђі, ђі! Ка- / жется" |
| рыма́wтыlђын | ckt | proposed |  | щавельныхъ листовъ | "sorrel leaves": the leaves of the plant, given as Polygonum polymorphum, whose root has another name | "Листья этого растенія называются рыма́wтыlђын" in the commentary to a Chukchi tale |
| Мэ́јӈы-lіlэ́lын | ckt | proposed |  | мелкая морская рыбка |  | footnote to a Chukchi tale: "Мэ́јӈы-lіlэ́lын — мелкая морская рыбка." |
| Ђаў | ckt | proposed |  |  | the cry of the strongest wolf on scenting a man, in a tale | wolf's cry in a Chukchi tale: "Самый сильный волкъ: «Ђаў, ђаў!" |
| ђаў | ckt | proposed | Ђаў |  |  | wolf's cry in a Chukchi tale: "Самый сильный волкъ: «Ђаў, ђаў!" |
| ӄаӄа́ | ckt | proposed |  |  | the chief wolf's exclamation on meeting a guest, in a tale | the chief wolf's cry in a Chukchi tale: "«Ӄаӄа́, ӄаӄа́, ӄаӄа́! Гдѣ-же" |
| рат̀һема́wӈын | ckt | proposed |  |  | a word of the Chukchi original of a tale's protest "I did it by chance!"; not glossed word by word | footnote "Еlо́! рат̀һема́wӈын ђѵ́м!" giving the original of the Chukchi tale's "я вѣдь невзначай²)!" |
| ђѵ́м | ckt | proposed |  |  | a word of the Chukchi original of a tale's protest "I did it by chance!"; not glossed word by word | footnote "Еlо́! рат̀һема́wӈын ђѵ́м!" giving the original of the Chukchi tale's "я вѣдь невзначай²)!" |
| Ђэту́мђӓ | ckt | proposed |  |  | the first word of the Chukchi title of tale 120, "Two Comrades" | title "Ђэту́мђӓ ӈі́рӓӄ. Два товарища." of a Chukchi text |
| Вэ́ӄӓн | ckt kpy | proposed |  | вахня, рыбка еще мельче, съ бѣлой чешуей |  | "Вэ́ӄӓн — вахня, рыбка еще мельче" in a Chukchi tale; as The Chukchee rules the same fish, veˊqän: "Chukchee and Koryak, veˊqän" |
| А́чеӄ-ӈа́ўс̧ӄат | ckt | proposed |  | утку-женщину |  | "А́чеӄ-ӈа́ўс̧ӄат — утку-женщину; утка — а́чеӄ" in the commentary to a Chukchi tale |
| Ђајмыча́wке̂ | ckt | proposed |  |  | a word of the Chukchi original of a tale's ending "He began to live richly; he got himself a dwelling"; not glossed word by word | footnote "Ђајмыча́wке̂, нымытва́ӈӈо́е̂." to the Chukchi tale "Эту жену домой привезъ. Сталъ жить богато" |
| нымытва́ӈӈо́е̂ | ckt | proposed |  |  | a word of the Chukchi original of a tale's ending "He began to live richly; he got himself a dwelling"; not glossed word by word | footnote "Ђајмыча́wке̂, нымытва́ӈӈо́е̂." to the Chukchi tale "Эту жену домой привезъ. Сталъ жить богато" |
| Ӄӓнпу́ђыткы | ckt | proposed |  | Воткните-же ставку | "Do set up the stake!": a call to put up the prizes for a race, laid by a willow twig stuck in the snow | footnote "Ӄӓнпу́ђыткы! Ставка кладется у тальничной вѣтки" to the Chukchi tale |
| Ајва́нат | ckt | proposed |  | приморское племя эскимосскаго происхожденія |  | footnote to a Chukchi tale, unmarked: "Ајва́нат — приморское племя эскимосскаго происхожденія." |
| Пічву́чін | ckt kpy | proposed |  | Хозяинъ дикихъ оленей | "the master of the wild reindeer", pictured as a tiny old man riding a reindeer; in a tale, a wrestler matched against the seal son-in-law | "Пічву́чін" in the tale; footnote: "называется также Пічву́чін"; as The Chukchee rules Pičvuˊčin, which it says "is known to the Koryak under" the same name |
| Кэў | ckt | proposed | кэў |  |  | shaman's call in the Chukchi tale: "Старичекъ морской шаманъ запѣлъ: «Кэў," |
| кэў | ckt | proposed |  |  | the old sea shaman's sung call at a ceremony, in a tale | the shaman's song: "кэў, кэў, кэў!» зоветъ, зоветъ, зоветъ" |
| Кэрђынэку | ckt | proposed |  | Свѣтъ | "Light", called on to appear in a shaman's song; the ending эку is added to names to ascribe them to the tan'gy | sung by the shaman in the Chukchi tale: "«Свѣтъ [Кэрђынэку]⁴) явись!»"; the footnote says the ending marks the name as a таньгинскій spirit's: "желаютъ приписать ихъ таньгамъ" |
| Ђык-та́м | ckt | proposed |  |  | a cry in the song of the seal son-in-law's shaman performance, in a tale | song in the Chukchi tale: "Запѣлъ дружокъ: «Ђык-та́м! э-ђэ-ђэ́!" |
| ђык | ckt | proposed |  |  | the Raven's exclamation in a Chukchi tale | "Говоритъ воронъ: «ђык! Ну-ка, на иную" (1-364); the reading the editor's, 2026-12-25, where «Бык» was keyed |
| э-ђэ-ђэ́ | ckt | proposed |  |  | a sung refrain in a shaman performance, in a tale | the friend's song: "э-ђэ-ђэ́! Ђык-та́м! э-ђэ-ђэ́!" |
| Јыlму́урђын | ckt | proposed |  | Разсѣшна |  | eagle's name in the Chukchi tale: "Пришелъ орелъ по имени Јыlму́урђын" |
| Bílli | ckt | proposed | bílli |  |  | eagle's cry in the Chukchi tale: "«Bílli, bílli, / bílli!» поетъ орелъ" |
| bílli | ckt | proposed |  |  | the eagle's song, as a spirit in a shaman performance in a tale | the eagle's cry: "bílli!» поетъ орелъ; «будешь заглядывать въ подземный міръ" |
| Э-ђэ-ђэ-ђэй | ckt | proposed |  |  | a sung refrain of the spirits and shamans in a tale | song in the Chukchi tale: "Горностай и орелъ поютъ по очереди" |
| Ђэй | ckt | proposed |  |  | a cry closing the song of the ermine and the eagle in a shaman performance | in the animals' song: "Э-ђэ-ђэ-ђэй! Ђэй, ђэй!» — «Довольно!»" |
| ђэй | ckt | proposed | Ђэй |  |  | in the same song: "Ђэй, ђэй!» — «Довольно!» говоритъ старикъ" |
| ы́lвін | ckt | proposed |  |  | the first word of ы́lвін е́тын, "the master of the wild reindeer" | "Хозяинъ дикихъ оленей ы́lвін е́тын называется также Пічву́чін" |
| Којма̀-ро́ӄыр | ckt | proposed |  | медуница | "medunitsa": here a buzzing insect that flies beside a wrestler in a tale | footnote to the Chukchi tale's «медуница»: "вмѣстѣ съ нимъ летаетъ меду- / ница²)"; "2) Којма̀-ро́ӄыр" |
| Емӈо́l-ык | ckt | proposed |  |  | one of the usual exclamations with which a shaman's listeners answer him | "Емӈо́l-ык! Ђыч! ха́јвє! — составляютъ обычныя отвѣтныя восклицанія" |
| ха́јвє | ckt | proposed |  |  | one of the usual exclamations with which a shaman's listeners answer him | "ха́јвє! — составляютъ обычныя отвѣтныя восклицанія / слушателей шамана" |
| Ку́ркыля | ckt | proposed |  | Ворона |  | Raven's name in the Chukchi tale: "«Приведите Ку́ркыля (Ворона)!»" |
| Ку́ркыль-дружокъ | ckt | proposed |  |  | the Raven (Ку́ркыль) with the Russian tag дружокъ, "little friend", as he is called to shamanize in a tale | "Ку́ркыль-дружокъ кричитъ: «Кау, кау!" |
| Ђоон-каlе | ckt | proposed | ђоон-каlе́ |  |  | Raven's song in the Chukchi tale: "Поетъ: «Ђоон-каlе, ђоон-каlе," |
| ђоон-каlе | ckt | proposed | ђоон-каlе́ |  |  | the same song: "ђоон-каlе, ђоон-каlе́! Э-ђэ-ђэ-ђэй!" |
| ђоон-каlе́ | ckt | proposed |  |  | the refrain of the Raven's shaman song, in a tale | refrain of Raven's song: "Поетъ: «Ђоон-каlе, ђоон-каlе, ђоон-каlе́!" |
| Ђоон-каlе́ | ckt | proposed | ђоон-каlе́ |  |  | Raven's song going west: "Ушелъ въ сторону Вечера. «Ђоон-каlе́," |
| ђоон | ckt | proposed |  |  | the first half of the refrain ђоон-каlе́ of the Raven's song, parted at a line end | in the refrain: "ђоон / каlе́, чіў, чіў!» Усталъ отъ воскликаній" |
| каlе́ | ckt | proposed |  |  | the second half of the refrain ђоон-каlе́ of the Raven's song, parted at a line end | in the refrain: "каlе́, чіў, чіў!» Усталъ отъ воскликаній" |
| чіў | ckt | proposed |  |  | a cry in the Raven's shaman song, in a tale | Raven's cry: "чіў, чіў!» Усталъ отъ воскликаній" |
| Ну́тэ-ӈэ́ут | ckt | proposed |  | имя, даваемое лисицѣ |  | "Ну́тэ-ӈэ́ут — имя, даваемое лисицѣ" |
| Ына́нкен | ckt | proposed |  |  | with ым, the Chukchi original of the fox's exclamation "Well, there you are!" | footnote phrase to the fox's words in the Chukchi tale: "2) Ына́нкен ым!"; "Лисичка, Земляная женщина, пришла: «Вотъ тебѣ на²)!" |
| Ху́јмэ-ӈэ́ўт | ckt | proposed |  | имя, даваемое мыши |  | "Ху́јмэ-ӈэ́ўт — имя, даваемое мыши" |
| Ны́пlыӈа | ckt | proposed |  | имя, даваемое жуку |  | "Ны́пlыӈа (имя, даваемое жуку)" |
| Аӄ-а | ckt | proposed | аӄ-а |  |  | fox's sniffing in the Chukchi tale: "Лисица при видѣ жира сопитъ: «Аӄ-а," |
| аӄ-а | ckt | proposed |  |  | the sound of the fox snuffling at the sight of fat, in a tale | the fox's sniffing: "сопитъ: «Аӄ-а, аӄ-а, аӄ-а!»" |
| Ђук-эн̀ | ckt | proposed |  |  | the opening cry of the polar bear's shaman song, in a tale | polar bear's song in the Chukchi tale: "Бѣлый медвѣдь поетъ: «Ђук-эн̀," |
| ђук-эн̀ | ckt | proposed | Ђук-эн̀ |  |  | the bear's song: "ђук-эн̀! Сильнѣе всѣхъ я!" |
| мэ́ј | ckt | proposed |  |  | part of the exclamation Ка́ко мэ́ј, footnoted as “an expression of astonishment” | exclamation in Chukchi tales: "Како мэ́ј! Ђу, ђу! Силачъ я!" |
| Ђу | ckt | proposed |  |  | a cry in the white bear's song as it is called to see a sick woman, in a Chukchee tale | the bear's cry: "Ђу, ђу! Силачъ я! Ђу!" |
| ђу | ckt | proposed | Ђу |  |  | the bear's cry: "ђу! Силачъ я! Ђу!» Дышетъ" |
| Јаў | ckt | proposed | јаў |  |  | the bear's breathing in the Chukchi tale: "«Јаў, јаў, јаў! Снова, снова!»" |
| јаў | ckt | proposed |  |  | a cry in the white bear's song as it is called to see a sick woman, in a Chukchee tale | the same cry: "јаў, јаў! Снова, снова!» Дышетъ у края торосовъ" |
| Ђооо | ckt | proposed |  |  | a cry in the white bear's song as it is called to see a sick woman, in a Chukchee tale | the bear's cry: "«Ђооо, ђооо! Кооой! Еще, еще!»" |
| ђооо | ckt | proposed | Ђооо |  |  | the same cry: "ђооо! Кооой! Еще, еще!»" |
| Эвээ́ | ckt | proposed |  |  | a cry in the white bear's song as it is called to see a sick woman, in a Chukchee tale | the bear's cry: "Дышетъ у конца песчаной косы: «Эвээ́!" |
| эвээ́ | ckt | proposed | Эвээ́ |  |  | the same cry: "эвээ́! Коонык! Коооонык! Ђооой!" |
| Ђооой | ckt | proposed |  |  | a cry in the white bear's song as it is called to see a sick woman, in a Chukchee tale | the bear's cry: "Коооонык! Ђооой! Э-ђэ-ђэ-ђэй!" |
| Ђэ́wјэ | ckt | proposed |  |  | a cry in the white bear's song as it is called to see a sick woman, in a Chukchee tale | the bear's cry: "Дышетъ сквозь ледяную / щель: «Ђэ́wјэ," |
| ђэ́wјэ | ckt | proposed | Ђэ́wјэ |  |  | the same cry: "ђэ́wјэ, кон, коооны́к!" |
| коооны́к | ckt | proposed |  |  | a cry in the white bear's song as it is called to see a sick woman, in a Chukchee tale | the bear's cry: "кон, коооны́к! Нерпичьяго дѣтеныша черезъ силу" |
| кооо́нык | ckt | proposed |  |  | a cry in the white bear's song as it is called to see a sick woman, in a Chukchee tale | in the bear's song: "Эвээ́ кооо́нык ђэwјэ́!... Свою бабушку" |
| ђэwјэ́ | ckt | proposed |  |  | a cry in the white bear's song as it is called to see a sick woman, in a Chukchee tale | in the bear's song: "кооо́нык ђэwјэ́!... Свою бабушку" |
| Вэ́ђ-ӈэ́ўт | ckt | proposed |  | имя, даваемое бѣлкѣ |  | "Вэ́ђ-ӈэ́ўт — имя, даваемое бѣлкѣ" |
| Ӈаус̧ӄађо́мкын | ckt | proposed |  | толпа женщинъ, ждущихъ жениха (плеяды) |  | "Ӈаус̧ӄађо́мкын — толпа женщинъ, ждущихъ жениха" |
| Кы́ткаw | ckt | proposed |  | искупительная плата шаману |  | "Кы́ткаw — искупительная плата шаману за опасности" |
| Тӓӄі-ӈэ́ўт | ckt | proposed | Тӓ́ӄі-ӈэ́ўт |  |  | footnote to the beetle-woman of the Chukchi tale: "Тӓӄі-ӈэ́ўт, см. выше № 26" |
| Вэрын-ым-э́ун | ckt | proposed |  | А ну васъ | "oh, away with you!"; said by a host dismissing those who have failed him | footnote phrase to the Chukchi tale: "5) Вэрын-ым-э́ун!"; "«А ну васъ⁵)!» говоритъ хозяинъ" |
| Ӄа-ӄа́ | ckt | proposed |  |  | an exclamation in tale dialogue, on greeting a visitor or finding someone in a plight | exclamation in Chukchi tales: "Говорятъ: «Ӄа-ӄа́! Гость? Пришелъ ты?»" |
| Ӄа-ӄа-ӄа́ | ckt | proposed |  |  | an exclamation in a Chukchee tale, on hearing who the visitors are | exclamation in the Chukchi tale: "«Ӄа-ӄа-ӄа́! Завтра будемъ совершать служеніе" |
| Ђо-ђо-ђо | ckt | proposed |  |  | a cry in an old man's shamanizing against visitors who have come for wives, in a Chukchee tale | old man's shaman song in the Chukchi tale: "Ђо-ђо-ђо! Ту́ðік, ту́ðік!" |
| Ту́ðік | ckt | proposed |  |  | a cry in an old man's shamanizing against visitors who have come for wives, in a Chukchee tale | the same song: "Ту́ðік, ту́ðік! Ђээ́э! Ту́ðік!" |
| ту́ðік | ckt | proposed | Ту́ðік |  |  | the same song: "ту́ðік! Ђээ́э! Ту́ðік! Кіто́ў," |
| Ђээ́э | ckt | proposed |  |  | a cry in an old man's shamanizing against visitors who have come for wives, in a Chukchee tale | the same song: "Ђээ́э! Ту́ðік! Кіто́ў, кіто́ў," |
| Кіто́ў | ckt | proposed | кіто́ў |  |  | the same song: "Ту́ðік! Кіто́ў, кіто́ў, кіто́ў!" |
| кіто́ў | ckt | proposed |  |  | a cry in an old man's shamanizing against visitors who have come for wives, in a Chukchee tale | the same song: "кіто́ў, кіто́ў! Ђэээ́! Жено- / отниматели это!" |
| Ђэээ́ | ckt | proposed |  |  | a cry in an old man's shamanizing against visitors who have come for wives, in a Chukchee tale | the same song: "Ђэээ́! Жено- / отниматели это!" |
| мэј | ckt | proposed | мэ́ј |  |  | exclamation in the Chukchi tale: "«Како / мэј!» кричитъ Айванъ силачъ" |
| Эўн-ну́тэт | ckt | proposed |  | два материка | "two continents"; where they meet, in a Chukchee tale | footnote phrase to the Chukchi tale: "1) Эўн-ну́тэт"; "Двое старшихъ братьевъ пошли туда, / гдѣ два материка¹) сходятся" |
| ӈа́нко | ckt | proposed |  |  | part of the phrase footnoted at “just wandered in here”, said by traders of their arrival | footnote phrase to the Chukchi tale: "2) Атта́w ӈа́нко мыђэ́нмык"; "такъ-себѣ сюда / забрели²)" |
| мыђэ́нмык | ckt | proposed |  |  | part of the phrase footnoted at “just wandered in here”, said by traders of their arrival | same footnote phrase: "Атта́w ӈа́нко мыђэ́нмык"; "такъ-себѣ сюда / забрели²)" |
| У́lвыlу | ckt | proposed |  |  | part of the phrase footnoted at “I will stand motionless”, said by a wrestler | footnote phrase to the Chukchi tale: "1) У́lвыlу мынэ́lјӓ̂ӄ"; "Я стану недвиженъ¹)!" |
| мынэ́lјӓ̂ӄ | ckt | proposed |  |  | part of the phrase footnoted at “I will stand motionless”, said by a wrestler | same footnote phrase: "У́lвыlу мынэ́lјӓ̂ӄ"; "Я стану недвиженъ¹)!" |
| Ане́ӄај | ckt | proposed |  |  | a Chukchee woman on the Rossomashya River from whom a tale was taken down in 1897 | the teller's name: "Записано отъ чукчанки Ане́ӄај" |
| Та́н̀ӈен-lѵ́мӈыl | ckt | proposed |  | Русская сказка |  | title of a Chukchi text: "Та́н̀ӈен-lѵ́мӈыl. Русская сказка" |
| Мэ́јны-јіlэ́іl | ckt | proposed |  | большая еврашка |  | "Мэ́јны-јіlэ́іl — большая еврашка" |
| Паlто́чһын | ckt | proposed |  | «пальто» … короткая куртка | "coat", "short jacket"; a direct loan from Russian as used on the Kolyma | Chukchi word borrowed from Russian: "Паlто́чһын — прямое заимствованіе" |
| Ка́ко | ckt | proposed | Како́ |  |  | exclamation in Chukchi tales: "потомъ проснулся, посмотрѣлъ. «Ка́ко мэ́ј²)!" |
| Ті́ркін | ckt | proposed |  |  | part of the phrase footnoted at “the son of the sun, the chief” | footnote phrase to the Chukchi tale: "1) Ті́ркін јыто́о, ті̀рк-э́рэм" |
| јыто́о | ckt | proposed |  |  | part of the phrase footnoted at “the son of the sun, the chief” | same footnote phrase: "Ті́ркін јыто́о, ті̀рк-э́рэм" |
| ті̀рк-э́рэм | ckt | proposed |  |  | part of the phrase footnoted at “the son of the sun, the chief” | same footnote phrase: "јыто́о, ті̀рк-э́рэм" |
| Ђыlђынӄа́ткен | ckt | proposed |  |  | part of the phrase Ђыlђынӄа́ткен мычу́кун, explained as “i.e. a shirt”, for a devil's “skin louse-holder” | "Ђыlђынӄа́ткен мычу́кун т. е. рубаха" |
| мычу́кун | ckt | proposed |  | рубаха |  | "Ђыlђынӄа́ткен мычу́кун т. е. рубаха" |
| Емӈо̀l-тө́мђын | ckt | proposed |  | спутника отъ скуки | "a companion against boredom"; the Chukchee original of the phrase, for the one a man in a tale takes along with him | footnote to the Chukchi tale's «спутника отъ скуки»: "Емӈо̀l-тө́мђын"; "взялъ товарища, спутника отъ скуки⁴)" |
| Тамен̀ӈа́-lа̀ўl | ckt | proposed |  | мастеръ | "master craftsman"; said of the eldest of five brothers in a tale, who makes arrows | footnote to the Chukchi tale's «мастеръ»: "4) Тамен̀ӈа́-lа̀ўl"; "Самый / старшій мастеръ⁴)" |
| Ӈа́wан̀-ва́lє | ckt | proposed |  | кроильный ножъ |  | "Ӈа́wан̀-ва́lє — кроильный ножъ, по формѣ похожій" |
| А̂тты́с̧ӄӓн | ckt | proposed |  | оторочка по подолу |  | "А̂тты́с̧ӄӓн — оторочка по подолу" |
| Эђэ́ј-ђэ́ј | ckt | proposed |  |  | a wife's cry in a tale as she weeps, longing for her husband | exclamation in the Chukchi tale: "Плачетъ. «Эђэ́ј-ђэ́ј! Кабы пришелъ человѣкъ" |
| Ныпчэ́јӈэӄін | ckt | proposed |  | тоскливые звуки | "melancholy sounds"; those a wife in a tale makes in her throat, longing for her husband | footnote word to the Chukchi tale: "2) Ныпчэ́јӈэӄін"; "горломъ дѣлаетъ / тоскливые звуки¹)" |
| Кӓкӓ̀-һу́нӓ | ckt | proposed |  | Выраженіе радостнаго изумленія | "an expression of joyful amazement" | wife's exclamation in the Chukchi tale: "Говоритъ: «Кӓкӓ̀-һу́нӓ¹)! Пришелъ нижній человѣкъ" |
| Ӈа́рђынен-wе́т̀һаw | ckt | proposed |  | Слово Ӈа́рђынен’а |  | title of a Chukchi text: "Ӈа́рђынен-wе́т̀һаw. Слово Ӈа́рђынен’а" |
| Ма́ђны | ckt | proposed |  | о́ставка, собраніе оставленныхъ на полѣ вещей, сложенныхъ въ груду | "ostavka", a collection of things left behind in the open, piled in a heap | footnote word in Chukchi tales: "Ма́ђны — о́ставка, собраніе оставленныхъ на полѣ вещей" |
| На́рђынен-ӓ̂́ттwэт | ckt | proposed |  | Судно На́рђынен’а |  | title of a Chukchi text: "На́рђынен-ӓ̂́ттwэт. Судно На́рђынен’а" |
| ӓ̂́ттwєт | ckt | proposed |  | судно | "vessel, boat"; the footnote says a tale has confused it with wє́т̀һаў "word" | "смѣшеніе словъ ӓ̂́ттwєт / «судно» и wє́т̀һаў «слово»" |
| wє́т̀һаў | ckt | proposed |  | слово |  | "ӓ̂́ттwєт / «судно» и wє́т̀һаў «слово»" |
| На́рђынен | ckt | proposed |  |  | a being in a tale who lives in a tent of red cloth, sees all that is done in the world and owns a wonderful vessel; owns the Word by which the whole world was made | name in the Chukchi tale: "На́рђынен живетъ въ шатрѣ изъ" |
| Јако́нне-lѵ́мӈыl | ckt | proposed |  | О Јӓку́ннін’ѣ сказка |  | title of a Chukchi text: "Јако́нне-lѵ́мӈыl. О Јӓку́ннін’ѣ сказка" |
| Ђы́нкы-ӈэ́ўт | ckt | proposed |  |  | the name of a girl in a tale | name in the Chukchi tale: "Была дѣвочка, имя Ђы́нкы-ӈэ́ўт" |
| Ђыто̀-каlе́lы | ckt | proposed |  | насѣкомое вродѣ Божьей коровки |  | "Ђыто̀-каlе́lы — насѣкомое вродѣ Божьей коровки" |
| Ке́рђыlын | ckt | proposed |  | насѣкомое |  | "Ке́рђыlын — насѣкомое" in the Chukchi tale's footnote |
| Емте́-ӄаl | ckt | proposed |  | побочень (парный вьюкъ) |  | "Емте́-ӄаl т. е. побочень" |
| Нанкачђа́т | ckt | proposed |  |  | a man's name: in a tale, a huge Chukchee champion clad in bearded-seal hide | the narrator's own side: "Наши: Нанкачђа́т, богатырь, одѣтый въ лахтачную одежду" |
| Тэмээрэчэӄӓј | ckt | proposed |  |  | a man's name: in a tale, the nimble companion of the champion Нанкачђа́т | "Товарищъ его Тэмээрэчэӄӓј тоже проворный" |
| Темээрэчэӄӓј | ckt | proposed |  |  | a man's name, another spelling of Тэмээрэчэӄӓј: the companion of Нанкачђа́т in a tale | "Темээрэчэӄӓј хочетъ его ударить ножомъ" |
| Ме́lђы-та́н̀ӈытан | ckt | proposed |  | русскій | "a Russian"; the Chukchee behind «огнивный таньгъ», "fire-striking tañg", said of Јӓку́ннін | "Ме́lђы-та́н̀ӈытан т. е. русскій" |
| Ора́wеðа | ckt | proposed |  |  | the first word of Ора́wеðа пера́ркын, the Chukchee behind "like a real human being"; the footnote says the Chukchee call themselves simply "people" | "чукчи / называютъ себя просто людьми" |
| пера́ркын | ckt | proposed |  |  | the second word of Ора́wеðа пера́ркын, the Chukchee behind "like a real human being" | "Въ противоположеніи съ другими племенами, чукчи / называютъ себя просто людьми" |
| Э́урђын | ckt | proposed |  |  | a man's name: in a tale, a young onlooker who shoots Јӓку́ннін in the eye | "молодой парень, выстрѣлилъ изъ лука стрѣлой изъ китоваго уса" |
| Э́тэl | ckt xcv | proposed |  | Чуванцы | "the Chuvantzy" | "заговорили люди Э́тэl¹), / убиваемые съ обѣихъ сторонъ (коряками и чукчами)"; as The Chukchee rules eˊtel, the Chuvantzy's self-name; the Materials' own lowercase э́тэl is ckt xcv |
| Јӓӄа̄́к | ckt | proposed |  |  | a man's name: a Chukchee from whom a tale was recorded at Akonaiko in 1897 | "Записано отъ чукчи Јӓӄа̄́к на урочищѣ" |
| Пэ́эк | ckt | proposed |  |  | a cape in a tale of the war with the Russians | "за / мысомъ Пэ́эк поставили подъ утесомъ"; place in the Chukchi tale |
| Нэ́тэна | ckt | proposed |  |  | the Russian genitive of Нэ́тэн, a land in a tale whose inhabitants hold a boat race | "устроили гонку судовъ жители Нэ́тэна"; place name, Russian ’а ending |
| Эка́люруна | ckt | proposed |  |  | the Russian genitive of the name of the place in a tale from which come two brothers born of a bitch | "два брата, рожденные сукой, изъ Эка́люруна" |
| Чі́кіl | ckt | proposed |  | деревянная палица, употребляемая при дрессированій пряговыхъ оленей для натягиванія правой возжи | "a wooden club used in breaking in draught reindeer, for drawing the right rein tight" | "деревянная палица, употребляемая при дрессированій пряговыхъ / оленей" |
| Омва́ан | ckt | proposed |  |  | a river in a tale | "По сію сторону рѣки Омва́ан жили двѣ семьи" |
| о́ставка | ru | proposed |  |  |  | "о́ставка, собраніе оставленныхъ на полѣ вещей"; the Russian word glossing Ма́ђны |
| скре́бокъ | ru | proposed |  |  |  | Russian word in the narrative, set with its stress: "также особый скре́бокъ, которымъ охотникъ за тюленями" (1-172) |
| облѣзло-хво́стаго | ru | proposed |  |  |  | Russian, a quoted insult set with its stress: "«Ты облѣзло-хво́стаго (волка) сынъ!»" (1-187) |
| Ке́куръ | ru | proposed |  | каменный столбъ причудливой формы | the Kolyma Russians' word for a tall pillar-like rock (as кеку́рья) | "4) Ке́куръ, по чукотски перка́пер, — каменный столбъ причудливой формы." (1-328) |
| о́ставкѣ | ru | proposed |  |  |  | Russian word in the narrative, as о́ставка: "на большой о́ставкѣ²) въ мѣшкѣ" (1-383) |
| что̀ | ru | proposed |  |  |  | Russian, the pronoun set with a grave for its stress: "Думаетъ, что̀ буду дѣлать." (1-422) |
| рі́lӄӓріl | ckt | proposed |  | моняло (мѣстн. русск. нар.), содержимое оленьяго желудка | "monyalo" (local Russian), the contents of a reindeer's stomach | "моняло (мѣстн. русск. нар.), содержимое оленьяго желудка"; the native word is the one glossed by the local Russian |
| А́јваłан | ckt | proposed |  | Живущихъ къ востоку | "those living to the east" | "содержимое оленьяго желудка. / 2) А́јваłан."; footnote to the Chukchi tale |
| ӄаре́м | ckt | proposed |  |  | the answer a man barring an ice-hole in a tale gives when told to get away | "Подошелъ къ проруби: «Ступай прочь!» — «Ӄаре́м, ӄаре́м!»"; cry in the Chukchi tale |
| Чі́чһы-ва́lын | ckt | proposed |  |  | the first part of Чі́чһы-ва́lын пче́каlђын, which the footnote renders literally as "a little bird that is under the armpits", a helper who follows shoulder to shoulder | "въ буквальномъ переводѣ «птичкой, находящейся / подъ мышками»" |
| Пlа́ккыӈо | ckt | proposed |  |  | a man's name: a Chukchee from whom a tale was recorded at the Anyui fortress in 1897 | "Записано отъ чукчи Пlа́ккыӈо въ Анюйской крѣпости" |
| Пэт-э̂́l | ckt | proposed |  | «старый снѣгъ» … «заростель» | "old snow", called "zarostel" by the Russians on the Kolyma: hardened snow that lies all summer in hollows and ravines | "буквально «старый снѣгъ», у русскихъ на Колымѣ «заростель»"; the native term, against the Russian one |
| ёкнуло | ru | proposed |  |  |  | "Сердце ёкнуло у сестры"; a Russian verb in the translation |
| Чѵмӈа̀-пера́lын | ckt | proposed |  |  | with јара́ӈы "tent", a tent that stands out in size among the others, like an old bull in a herd | "шатеръ, который тамъ-же выдается вели- / чиной среди другихъ шатровъ" |
| Јо-о́к | ckt | proposed |  |  | a call in a tale, like a loon's, by which brothers summon their sister at dawn | "Позвали: «Јо-о́к, јо-о́к!» Какъ гагара"; call in the Chukchi tale |
| јо-о́к | ckt | proposed |  |  | a call in a tale, like a loon's, by which brothers summon their sister at dawn | "«Јо-о́к, јо-о́к!» Какъ гагара"; call in the Chukchi tale |
| Ча́wчу | ckt kpy | proposed |  |  | what a tale calls the man who draws his bow and shoots a Russian through a hollow tree | "«А что?» кричитъ Ча́wчу, / «такъ ты будешь?»"; a name that is the word Čauˊču, "reindeer man", takes that word's ruling in The Chukchee: "the Reindeer Koryak call themselves in a similar way Čauˊču" |
| Эрмэ́чын | ckt | proposed |  |  | the one who in a tale answers a woman's wish that her husband might try a great bow; э́рмэчын is elsewhere the original of «вождя», "chief" | "говоритъ Эрмэ́чын, «развѣ онъ натянетъ, негодяй, не пустословь!»" |
| чі́кіl | ckt | proposed |  | оленью палицу | "a reindeer club"; an arrow in a tale is as big as one | "величиною стрѣла съ оленью палицу (чі́кіl)" |
| рымајӈа́wђо | ckt | proposed |  | воспитанникъ | "foster-son" | "Та́lо, таньгинскій воспитанникъ."; word of the tale's Chukchi title line |
| Ча́wчуwат | ckt ypk | proposed |  | Оленные чукчи | "the Reindeer Chukchee" | "Убѣгали Ча́wчуwат¹), преслѣдуемыя таньгами"; footnote "Оленные чукчи"; as The Chukchee rules Čawčuwaˊt, the "Reindeer tribe" the Asiatic Eskimo also call themselves |
| ма́ку | ru | proposed |  | мѣховой клапанъ, который привязываютъ снизу маленькимъ ребятишкамъ | "a fur flap tied on below to small children"; the accusative of the local Russian мака | "на мѣстномъ русскомъ нарѣчіи мака"; accusative of the local Russian word |
| Мэ́й | ckt | proposed |  |  | a word of address that opens speech in the tales, answered in the fables by Вуй | "Пошелъ, смотритъ. «Мэ́й, мальчикъ!"; address in Chukchi tales, the fables told "отъ чукчанки" |
| Ма́кє | ckt | proposed |  | мѣховой клапанъ, который привязываютъ снизу маленькимъ ребятишкамъ | "a fur flap tied on below to small children"; called мака in the local Russian | "на мѣстномъ русскомъ нарѣчіи мака — мѣховой клапанъ"; the headword is the native word, мака the Russian |
| А̂каlе́ӈђырђын | ckt | proposed |  | источникъ страха | "a source of fear", literally; the Chukchee behind «Это страхъ», "This is a terror!" | "собств. источникъ страха" |
| Wу́lђы-ӄаанма́тірђын | ckt | proposed |  | главный осенній праздникъ | "the chief autumn festival" | "главный осенній праздникъ" |
| Ђэ́кэ́ӈыlын | ckt | proposed |  | человѣкъ, ѣдущій на санкахъ, запряженныхъ оленями; вообще путникъ | "a man riding a sledge drawn by reindeer; in general, a traveller" | "человѣкъ, ѣдущій на санкахъ, запряженныхъ оленями" |
| Омрыта́ђын | ckt | proposed |  |  | a man's name in a Chukchee tale: the father of three brothers, one of them carried off by the Tannit | "Я сынъ Омрыта́ђын’а. Насъ было три брата" |
| Ма̂ме́јочһын | ckt | proposed |  | кожаный колчанъ для стрѣлъ, на мѣстн. русск. нар. тулъ | "a leather quiver for arrows, in the local Russian dialect tul" | "кожаный колчанъ для стрѣлъ, на мѣстн. русск. нар. тулъ" |
| Һытһа̀-ӄа́ат | ckt | proposed |  | олени, запрягаемые съ ранней осени, наиболѣе послушны | "reindeer harnessed from early autumn, the most obedient" | "олени, запрягаемые съ ранней осени, наиболѣе послушны" |
| Е́ўр | ckt | proposed |  |  | part of the phrase footnoted “if I am to you a wild reindeer”, the rest of the sentence being understood | "«если я являюсь для тебя дикимъ оленемъ»" |
| інэlђы́ркын | ckt | proposed |  |  | part of the phrase footnoted “if I am to you a wild reindeer”, the rest of the sentence being understood | "«если я являюсь для тебя дикимъ оленемъ». / Вторая половина фразы подразумѣвается" |
| Мімlыlђы́і̂ | ckt | proposed |  | талыя воды | "meltwater"; the waters that come with spring | "На пятый день пришелъ вмѣстѣ съ обозомъ"; footnote word of the Chukchi tale of Ta'lo |
| Ађта́ђо | ckt | proposed |  | оленье стадо, гонимое сзади обоза | "a reindeer herd driven behind the baggage train" | "оленье стадо, гонимое сзади обоза" |
| А̂ттымlө̂́-lѵ́мӈыl | ckt | proposed |  | Сказка объ А̂́ттымlу̂ | "The tale of Attymlu"; the title of a Chukchee tale about a strong man | "Сказка объ А̂́ттымlу̂."; word of the tale's Chukchi title, told "отъ чукчи Айвана" |
| Нымытва́ӈӈоат | ckt | proposed |  | зажили | "began to live"; footnoted where the brothers, grown rich, live on in their settlement | "и зажили¹) на жительствѣ"; footnote word of a tale recorded "отъ чукчи кривого" |
| Аттымlу̂ | ckt | proposed | А̂́ттымlу̂ |  |  | "Аттымlу̂ или А̂́мlу — Костяное лицо"; name the hero of the Chukchi tale bears |
| А̂́мlу | ckt | proposed | А̂́ттымlу̂ |  |  | "или А̂́мlу — Костяное лицо" |
| Тэмээрэ́чэӄӓј | ckt | proposed |  |  | a man's name: the orphan boy, later a strong man, who is the hero of tale 137 | "Сирота ребенокъ, отца убили таньги, жилъ съ людьми" |
| А́ны | ckt | proposed |  | Слово обращенія | "a word of address"; the orphan boy's exclamation to the last of the drivers who refuse him a ride | "«пусть у заднихъ!» — «А́ны¹)! Вѣдь нѣтъ больше никого!»"; footnote "Слово обращенія" |
| ніўӄӓэт | ckt | proposed |  |  | a word of the Chukchee sentence footnoted at “вотъ кого отправили [на тотъ свѣтъ]” (“look whom he has sent [to the other world]”), said by the tangi over their dead champion | "2) Ка́ко! ніўӄӓэт" |
| wотӄана́јӈын | ckt | proposed |  |  | a word of the Chukchee sentence footnoted at “вотъ кого отправили [на тотъ свѣтъ]” (“look whom he has sent [to the other world]”), said by the tangi over their dead champion | "wотӄана́јӈын ѵм нэнэwкэ́wкӓ̂н" |
| нэнэwкэ́wкӓ̂н | ckt | proposed |  |  | the last word of the Chukchee sentence footnoted at “вотъ кого отправили [на тотъ свѣтъ]” (“look whom he has sent [to the other world]”), said by the tangi over their dead champion | "ѵм нэнэwкэ́wкӓ̂н." |
| Ті́нэ | ckt | proposed |  | легкій бичъ оленьяго ѣздока | "the light whip of a reindeer driver" | "легкій бичъ оленьяго ѣздока" |
| Рыте́ӄаw | ckt | proposed |  | дикаго-быка | "of a wild bull"; footnoted where the reindeer staked as a race prize is called the son of a wild bull | "Что-же! ... Обыкновенная сказочная вставка"; footnote word to the Chukchi tale |
| Тэмээрэ́чевы | ckt | proposed | Тэмээрэ́чэӄӓј |  |  | "Вотъ Тэмээрэ́чевы¹) пришли"; Russian plural possessive on the hero's name |
| Тэмээрэчэӄӓ́јынті | ckt | proposed |  |  | the Chukchee form of the name Тэмээрэ́чэӄӓј footnoted at “Тэмээрэ́чевы пришли”, in the cry “here come Тэмээрэ́чэӄӓј’s folk” | "Поѣхали домой. Говоритъ дядя: «Ну, ну, поѣдемъ!" |
| Мы́тӄӓӄај | ckt | proposed |  | Dim. отъ мы́тӄӓмыт — тюленій жиръ | "diminutive of мы́тӄӓмыт, seal blubber"; a man's name: an orphan, hero of tale 138, written Мы́ткакай in the translation | "Dim. отъ мы́тӄӓмыт — тюленій жиръ" |
| Ӄа́єlӄај | ckt | proposed |  |  | a man's name: the second orphan of tale 138, written Ка́элькай in the translation; a footnote on the names explains Ӄа́єl as “rotten wood” | "Мы́ткакай и Ка́элькай."; word of the tale's Chukchi title, told "отъ чукчи Чо́но" |
| Мы́ткакай | ckt | proposed | Мы́тӄӓӄај |  |  | "Имя Мы́ткакай²) сирота; другой сирота Ка́элькай" |
| Ка́элькай | ckt | proposed | Ӄа́єlӄај |  |  | "другой сирота Ка́элькай" |
| Ка́элькая | ckt | proposed | Ӄа́єlӄај |  |  | "У Ка́элькая / есть сестра. Живутъ на морѣ" |
| Мы́ткакаю | ckt | proposed | Мы́тӄӓӄај |  |  | "Говоритъ Мы́ткакаю Ка́элькай: «Женись на моей сестрѣ!»" |
| Ка́элькаю | ckt | proposed | Ӄа́єlӄај |  |  | "Вернулся, говоритъ Ка́элькаю: «Невзначай нашелъ жилище" |
| мы́тӄӓмыт | ckt | proposed |  | тюленій жиръ | "seal blubber"; the word from which the name Мы́тӄӓӄај is formed | "отъ мы́тӄӓмыт — тюленій жиръ" |
| Ӄа́єl | ckt | proposed |  | гнилое дерево | "rotten wood"; footnoted to explain the name Ӄа́єlӄај | "Ӄа́єl «гнилое дерево»" |
| Ӈэw-іткэ́lін | ckt | proposed |  |  | the first word of the phrase footnoted at “жилище женоотнимателей” (“the dwelling of the wife-takers”) | "3) Ӈэw-іткэ́lін јара́ӈы."; footnote to the Chukchi tale |
| Ӈэw-туlэ́тыlын | ckt | proposed |  |  |  | "4) Ӈэw-туlэ́тыlын ӓ̂ттwэт нытэ́јкыркын."; footnote to the Chukchi tale |
| ӓ̂ттwэт | ckt | proposed |  |  |  | "Ӈэw-туlэ́тыlын ӓ̂ттwэт нытэ́јкыркын"; footnote to the Chukchi tale |
| нытэ́јкыркын | ckt | proposed |  |  |  | "ӓ̂ттwэт нытэ́јкыркын."; footnote to the Chukchi tale |
| Lо́lђыlын-богатырь | ckt | proposed | Lо́lђыlын |  |  | "Говоритъ первый братъ: «Да, это Lо́lђыlын-богатырь / спитъ!»"; Chukchi name with Russian богатырь |
| Мы́ткакаево | ckt | proposed | Мы́тӄӓӄај |  |  | "Lо́lђыlын испортилъ / Мы́ткакаево судно чарами"; Russian possessive on the name |
| Мы́ткакаемъ | ckt | proposed | Мы́тӄӓӄај |  |  | "послѣдовала за / Мы́ткакаемъ, ибо боится мужа" |
| Чо́но | ckt | proposed |  |  | a man's name: a Chukchee from whom tales were recorded at the Anyui fortress | "Записано отъ чукчи Чо́но въ Анюйской крѣпости" |
| Каlђе́-кѐðа̂н | ckt | proposed |  | Одѣтый въ цѣльно сшитое платье | "the one dressed in a garment sewn all in one piece"; hero of tale 139, a grown man the size of a child who wears children's dress | "Одѣтый въ цѣльно сшитое платье."; the tale's Chukchi title |
| Кема́wкурђын | ckt | proposed |  |  | one of two words footnoted at “задерживаюсь, черезъ него скука” (“I am being delayed; he makes it tedious”), a visitor's message | "Пошли и принесли, поставили на землю. «Вотъ гости!"; footnote word to the Chukchi tale |
| аlара́ырђын | ckt | proposed |  |  | one of two words footnoted at “задерживаюсь, черезъ него скука” (“I am being delayed; he makes it tedious”), a visitor's message | "«Вотъ гости! Принесите ѣду!»"; footnote word to the Chukchi tale |
| Э́јву-э́рэм | ckt | proposed |  | начальника страны Эйву | "of the chief of the land Эйву"; a man-eating chief across the sea in a Chukchee tale | "Айваны — эскимосское племя"; the Chukchi tale's word for the Aivan chief, not an Eskimo's own |
| А́јван | ckt | proposed |  |  | a man's name: a Chukchee from whom tales were recorded at the place Акона́јке | "Записано отъ чукчи А́јван’а на урочищѣ" |
| Э́рмэчын | ckt | proposed | э́рмэчын |  |  | "Морской (житель) силачъ¹), многихъ сосѣдей рядомъ жилища"; word of the Chukchi tale's title and footnote |
| ты́мјо | ckt | proposed |  |  | the second word of the title of tale 140, given in Russian as “Насильникъ убитый” (“The oppressor killed”) | "Насильникъ убитый. / Морской (житель) силачъ¹)"; word of the tale's Chukchi title |
| А̂́ттыlын | ckt | proposed |  | на собакахъ ѣдущій | "one driving dogs" | "Собака, величиной съ быка, вмѣстѣ съ нимъ"; footnote word to the Chukchi tale |
| Ђы́lђыl | ckt | proposed |  | «торосъ», неровныя ледныя глыбы, нагроможденныя на поверхности ледяныхъ полей | "‘toros’ (in the Russian of the Kolyma), rough blocks of ice piled up on the surface of ice fields" | "на русско-колымскомъ нарѣчій «торосъ», неровныя ледныя глыбы"; the native word glossed by the Russian one |
| Пана̀аlынlыта́тірђын | ckt | proposed |  | унесеніе покойника, похороны | "properly, the carrying away of the dead; funeral" | "собств. унесеніе покойника, похороны" |
| Нуwікыпчы́ткукӓэт | ckt | proposed |  | пріобрѣли зрѣлое тѣло | "acquired a mature body"; said of twin boys growing up | "Выросли быстро; пріобрѣли зрѣлое тѣло³)"; footnote word to the Chukchi tale |
| Аачекы́јӈыт | ckt | proposed |  | парнищами | "big lads" (in the instrumental case: “became big lads”) | "стали / парнищами⁴). Постоянно эти парни"; footnote word to the Chukchi tale |
| Ӄо̀н-ра́lын | ckt | proposed |  | однодомному | "to the one-house (man)": a reindeer owner who lives apart with a single tent | "Отъ морскихъ людей ушелъ къ людямъ оленнымъ"; footnote word of the Chukchi tale page |
| Тэ́wрыт | ckt | proposed |  | основныхъ стоячихъ шестовъ | "the main upright poles" of a tent | "одинъ изъ основныхъ стоячихъ шестовъ¹) согнулъ лукомъ" |
| Ӈы̆ро́нен | ckt | proposed |  |  | the possessive form of the man's name Ӈы̆ро́н, in the tale title rendered “Обычай Ӈыро́н’а” (“Ngyron's custom”) | "Записано отъ чукчи Ӈы̆ро́н’а въ 1896 г." |
| Та́н̀ӈа-аа́чек | ckt | proposed |  | таньгинскій парень | "the tangi lad"; the name the tale gives Olka Kazanov, a Russian townsman who grew up among the Chukchee | "Здѣсь Олька названъ Та́н̀ӈа-аа́чек" |
| А́ӈӄаl-аа́чек | ckt | proposed |  | приморскій парень | "the coast lad", one of the two young men of tale 141 | "приморскій парень²) убиваетъ тюленей" |
| Туwђо́т | ckt | proposed |  | обѣтные олени | "vowed reindeer": reindeer promised for slaughter, here by an old man since dead | "олени, обѣщанные для убоя старикомъ покойникомъ" |
| Уккэ́ӈчі | ckt | proposed |  | балахонъ | "a loose smock", an overgarment | "верхней запасной одежды нѣтъ, только одинъ балахонъ⁴)" |
| Ђэ́wы | ckt | proposed |  |  | a word of the song a wolf sings in a Chukchee tale as it goes off to find a lost herd | "Волкъ поетъ при уходѣ: «Ђэ́wы утӓ́!" |
| утӓ́ | ckt | proposed |  |  | a word of the song a wolf sings in a Chukchee tale as it goes off to find a lost herd | "«Ђэ́wы утӓ́! Ђэ́wы утуу!" |
| кооо́ј | ckt | proposed |  |  | a word of the song a wolf sings in a Chukchee tale as it goes off to find a lost herd | "Волкъ поетъ при уходѣ" |
| Ӈы̆ро́н | ckt | proposed |  |  | a man's name: a Chukchee teller of tales recorded at Akonaika, by origin a coast man, who became a shaman | "Записано отъ чукчи Ӈы̆ро́н’а въ 1896 г." |
| а́нӄаlын | ckt | proposed |  | приморскій | "maritime", a man of the sea coast | "по происхожденію а́нӄаlын / т. е. приморскій" |
| нарһынеwа́јпу | ckt | proposed |  | изъ внѣшняго міра | "from the outer world"; the source of the revelations that made a Chukchi man a shaman | "рядъ откровеній изъ внѣшняго міра / (нарһынеwа́јпу)"; Chukchi teller, unmarked |
| Тэlпы́ӈэнӓ | ckt | proposed |  |  | a possessive form of the shaman woman's name, in the title of vision 142, which the page gives in Russian as "Видѣніе Тэльпы́нги" (Telpynga's vision) | "Тэlпы́ӈэнӓ lо́о. Видѣніе Тэльпы́нги."; native title of a Chukchi text |
| Тэльпы́нги | ckt | proposed | Тэ́lпыӈэ |  |  | "Видѣніе Тэльпы́нги." in a Chukchi text, unmarked |
| Ті́рэк-э́рмін | ckt | proposed |  |  | in the phrase Ті́рэк-э́рмін ну́тэнут, which the page says is what the Chukchi call the Russian state; it footnotes "the land of the Sun Ruler" | "такъ называютъ чукчи Русское государство" |
| Іӈыпчі́кіт | ckt | proposed |  | морскіе оборотни | "sea shape-shifters"; beings who carry the girl of a shaman's vision across the ice floes | "4) Іӈыпчі́кіт."; footnote giving the native word of a Chukchi text |
| Мѵђ-һу́јһу-вэ́эм | ckt | proposed |  | Рѣку многихъ домовъ … р. Анадыръ | "the River of Many Houses … the river Anadyr"; the name the vision gives the Anadyr | "такъ названа здѣсь р. Анадыръ"; name as the Chukchi text has it |
| Та́н̀ӈын | ckt | proposed |  |  | first word of the phrase Та́н̀ӈын ре́т ја́анен, footnoting "the Tangit road": the road from the Anyui fort to the Anadyr used by Russians and Chuvans | "Та́н̀ӈын ре́т ја́анен т. е. дорогу ведущую"; native phrase of a Chukchi text |
| ре́т | ckt | proposed |  |  | middle word of the phrase Та́н̀ӈын ре́т ја́анен, footnoting "the Tangit road" from the Anyui fort to the Anadyr | "ре́т ја́анен т. е. дорогу ведущую изъ Анюйской крѣпости" |
| ја́анен | ckt | proposed |  |  | last word of the phrase Та́н̀ӈын ре́т ја́анен, footnoting "the Tangit road" from the Anyui fort to the Anadyr | "ја́анен т. е. дорогу ведущую изъ Анюйской крѣпости" |
| Кавра́lыт | ckt | proposed |  | бродячими торговцами | "wandering traders" (instrumental, as the sentence has it) | "4) Кавра́lыт."; footnote giving the native word of a Chukchi text |
| Ранкаlө́рђын | ckt | proposed |  |  | a name in a shaman woman's vision: a lame one who promised to mend her body so that her children would not die, and spoiled everything | "Сказалъ хромой / Ранкаlө́рђын"; name in a Chukchi vision |
| Ӄачыкы́чһеча | ckt | proposed |  | мужеподобная шаманка | "a manlike woman shaman"; one who by the spirits' order takes on a man's guise | "Ӄачыкы́чһеча — мужеподобная шаманка"; unmarked, Chukchi text |
| јырка̂́-lа́ўl-ва́ырђын | ckt | proposed |  | женоподобному шаманству мужчинъ | "the womanlike shamanism of men" (dative); the counterpart of the woman shaman who takes a man's guise | "женоподобному шаманству мужчинъ (јырка̂́-lа́ўl-ва́ырђын)" |
| Нымту́мђын | ckt | proposed |  | стойбищѣ | "camp" (locative, "at the camp"), where the woman of the vision worked for poor neighbours | "2) Нымту́мђын."; footnote giving the native word of a Chukchi text |
| Рі́lӄӓріl | ckt | proposed |  | «моняло» … полупереваренное содержимое оленьяго желудка | "monyalo" (the local Russian word) … the half-digested contents of a reindeer's stomach, which the woman of the vision ate | "Рі́lӄӓріl, на мѣстномъ русскомъ нарѣчіи «моняло»"; native term set against the Russian one |
| Тэ́lпыӈэ | ckt | proposed |  |  | a woman's name: a Chukchi shaman of about fifty, well known near the Pogynden River, whose vision is told | "Тэ́lпыӈэ, чукчанка лѣтъ пятидесяти" |
| Віlіwку́јђун | ckt | proposed |  | Торговой крѣпости | "the Trading Fort" (genitive), where the woman of the vision meant to go to the Russians | "1) Віlіwку́јђун."; footnote giving the native word of a Chukchi text |
| Ја́ра-wу́кун | ckt | proposed |  | Каменный Шатеръ … Сопка на верховьяхъ Большой рѣки | "Stone Tent" … a hill on the upper reaches of the Great River | "Ја́ра-wу́кун — Сопка на верховьяхъ Большой рѣки"; unmarked, Chukchi text |
| Пэӈэ́ӈ | ckt | proposed |  |  | what voices call, from far off, to a long-haired girl who appears in a shaman's vision | "зовутъ ее издали: «Пэӈэ́ӈ, Пэӈэ́ӈ, иди сюда!»"; call in a Chukchi vision |
| Кора́wђена | ckt | proposed |  |  | a possessive form of the shaman's name, in the title of vision 144, which the page gives as "Видѣніе Кора́wђе" (Korawge's vision) | "Видѣніе Кора́wђе. Кора́wђена lо́о."; native title of a Chukchi text |
| Кара́wђе | ckt | proposed | Кора́wђе |  |  | "Разсказано шаманомъ Кара́wђе на р. Погинденѣ" |
| Крэ́кай | ckt | proposed |  |  | a man's name: a deceiver in a Chukchi tale who fled with his people over the sea, where they never die | "Былъ Крэ́кай, любилъ онъ обманывать людей."; hero of a Chukchi tale |
| Ыкырга́уме | ckt | proposed |  |  | the dwellers of an island at the far corner of the earth, in a Chukchi tale | "островъ, на которомъ живутъ Ыкырга́уме"; unmarked, Chukchi tale |
| Крэ́кая | ckt | proposed | Крэ́кай |  |  | "хотѣли попытаться до- / стигнуть земли Крэ́кая"; Chukchi tale |
| Увэ́ургинъ | ckt | proposed |  |  | a man's name: a Chukchi warrior in a tale who shoots young Yakunin, the Russian leader's son | "выстрѣлилъ Увэ́ургинъ и попалъ / ему стрѣлой въ лобъ"; a Chukchi warrior in the tale |
| Ме́ркичкин | ckt | proposed |  |  | a swear word (the footnote calls the phrase with тури a curse), said by a Lamut in a tale | "«Ме́ркичкин тури¹)!» говоритъ ламутъ"; footnote "Ругательство"; no language named for the word, Chukchi text |
| Этты́ђын | ckt | proposed |  |  | a man's name: a Chukchi teller of tales on the Omolon River | "Разсказано чукчей Этты́ђын’омъ на р. Омолонѣ." |
| Јэ́тјі | ckt | proposed |  |  | a woman's name: a Chukchi teller of tales on the Omolon River | "Разсказано чукчанкой Јэ́тјі на р. Омолонѣ." |
| тађа́м | ckt | proposed | Тађа́м |  |  | "Только «тађа́м¹)!» никто не говоритъ."; unmarked, Chukchi tale |
| Тађа́м | ckt | proposed |  | ну! | "well!, come on!"; said when inviting to table, at the start of a race, at parting, etc. | "Тађа́м — ну! говорится при приглашеніи къ столу" |
| Киріа́нво | ckt | proposed |  |  | a man's name: the hero of a Chukchi tale, who turns into a wild goose to bring a carried-off girl home | "Киріа́нво и Ярына́утъ. / Жилъ старикъ со старухой"; name in a Chukchi tale |
| Ярына́утъ | ckt | proposed |  |  | a woman's name: a herder's only daughter in a Chukchi tale, carried over the sea by a Kele | "Ярына́утъ одна съ / утра до вечера"; name in a Chukchi tale |
| а́нво-о-о | ckt | proposed |  |  | not a word of its own: the end of the goose's cry Кирі- / а́нво-о-о, the hero's name Киріа́нво drawn out, broken across 1-456 and 1-457 | "а́нво-о-о!» запѣлъ снова гусь"; the goose sings a name in a Chukchi tale |
| Ӄарэ́м | ckt | proposed | Ӄаре́м |  |  | "Я тебѣ пестрый табунъ дамъ!» — «Ӄарэ́м!»"; the raven's answer in a Chukchi tale |
| Аткаlі́рђын | ckt | proposed |  |  | a man's name: a Chukchi teller of tales on the Omolon River | "Разсказано чукчей Аткаlі́рђын’омъ на р. Омолонѣ." |
| ке́ркер | ckt | proposed |  | женское платье | "woman's garment" | "ке́ркер — женское платье"; unmarked, Chukchi tale |
| Рана́ургину | ckt | proposed | Рана́ургинъ |  |  | "шепчетъ баба Рана́ургину"; name in a Chukchi tale |
| Рана́ургинъ | ckt | proposed |  |  | a man's name: a shaman in a Chukchi tale who travels with his wife and child and escapes a Kele | "говоритъ Рана́ургинъ, «мы твои / родники.»"; name in a Chukchi tale |
| Рана́ургиномъ | ckt | proposed | Рана́ургинъ |  |  | "«съ Рана́ургиномъ смѣяться надо мной"; name in a Chukchi tale |
| Рына́ургинъ | ckt | proposed | Рана́ургинъ |  |  | "«Посмотри», говоритъ Рына́ургинъ"; name in a Chukchi tale |
| э́пlӓкӓт | ckt | proposed |  | Метательное оружіе | "throwing weapon": thongs tipped with bone claws, used against the Kele in a tale; the Chaun Chukchi still hunt moulting geese with it | "э́пlӓкӓт до сихъ поръ въ употреблоніи у чаунскихъ / чукочъ" |
| Мэнуру́вія | ckt | proposed |  |  | a village in a Chukchi tale, which has a chief | "Былъ въ селеніи Мэнуру́вія начальникъ"; unmarked, tale told by a Chukchi |
| Кветчо́унъ | ckt | proposed |  |  | a man's name: the brother of a village chief in a Chukchi tale, who harnesses people to his sledge | "Имя ему было Кветчо́унъ."; name in a tale told by a Chukchi |
| Кве́тчо́унъ | ckt | proposed | Кветчо́унъ |  |  | "Кве́тчо́унъ ѣхалъ / впереди всѣхъ"; same hero, tale told by a Chukchi |
| Ко́тэнъ | ckt | proposed |  |  | a village in a Chukchi tale, across a large bay, whose people live by netting fish | "пришли въ селеніе Ко́тэнъ"; unmarked, tale told by a Chukchi |
| Кветчо́уна | ckt | proposed | Кветчо́унъ |  |  | "не стало у Кветчо́уна корму для / собакъ"; name in a tale told by a Chukchi |
| Кветчо́уну | ckt | proposed | Кветчо́унъ |  |  | "Кветчо́уну выговаривать: «Зачѣмъ ты у всѣхъ жителей отнялъ ѣду" |
| Кіа́łын | ckt | proposed |  |  | a man's name: a Chukchi teller of a tale on the Kamennaya River | "Разсказано чукчей Кіа́łын на р. Каменной." |
| Nекрасовъ | none | ratified |  |  |  | a Latin N set for the Cyrillic Н: the surname Некрасовъ, which rulings/errata.md corrects (the editor, 2026-12-23) |
| терк-арм-ора́wеðат | ckt | ratified |  | людей солнечнаго владыки | "people of the solar lord"; Ајӈан̀ва́т's designation for the Chukchee people | "солнечнаго владыки», терк-арм … -ора́wеðат, онъ" (1-022), the compound set across a line with its hyphen opening the next; its pieces are ruled ckt |
| еlђ-а́ӈӄа-ӈаw-јыто́от | ckt | ratified |  | дѣтьми бѣломорской женщины | "children of the white-sea woman"; what the Chukchee call themselves in their traditions | "бѣломорской женщины еlђ … -а́ӈӄа-ӈаw-јыто́от; соотвѣтственно" (1-026), the compound set across a line with its hyphen opening the next; its pieces are ruled ckt |
| ӄор-емте́-ӄа́а-ра́мкын | ckt | ratified |  | несомый оленемъ оленный человѣкъ | "reindeer man carried by a reindeer"; the Chukchee name for the Lamut (Tungus) | "частности ламутъ ӄор-емте́ … -ӄа́а-ра́мкын «несомый" (1-030), the compound set across a line with its hyphen opening the next; its pieces are ruled ckt |
| еўча̀ӈ-ра́мкын | ckt | ratified |  | нижній народъ | "lower people"; what people of the earth call themselves when in the upper people's country | "сами себя еўча̀ӈ … -ра́мкын «нижній" (1-032), the compound set across a line with its hyphen opening the next; its pieces are ruled ckt |
| ра́lе-ана́тте | ckt | ratified |  | «звѣзды, катающіяся съ горы» … падающія звѣзды | "stars sliding down a hill", "falling stars" | "съ горы» (ра́lе … -ана́тте т." (1-033), the compound set across a line with its hyphen opening the next; its pieces are ruled ckt |
| ты́мкыlђы-lэ́ўт | ckt | ratified | Ты́мкыlђы-lэ́ўт |  |  | "кошечной головы (ты́мкыlђы … -lэ́ўт), онъ" (1-040), the compound set across a line with its hyphen opening the next; its pieces are ruled ckt |
| пѐч-ајӈа́ырђын | ckt | ratified |  | горлохрипѣніе | "throat-rattling": a kind of singing with a simple dance, a contest amusement of young girls | "называемое горлохрипѣніе пѐч … -ајӈа́ырђын. Оно" (1-056), the compound set across a line with its hyphen opening the next; its pieces are ruled ckt |
| ђыну̀н-ну́тэнут | ckt | ratified |  | центральная часть чукотской территоріи | "the central part of Chukchee territory", equally far from the Kolyma River and Bering Strait | "срединной земли; ђыну̀н … -ну́тэнут называется" (1-073), the compound set across a line with its hyphen opening the next; its pieces are ruled ckt |
| ја́нр̌а-ӄоlе́т | ckt | ratified |  | особые голоса | "special voices"; a name for the spirits the shaman calls and controls, usually by ventriloquism | "называются также ја́нр̌а … -ӄоlе́т —" (1-074), the compound set across a line with its hyphen opening the next; its pieces are ruled ckt |
| тен-ко́јӈын | ckt | ratified |  | стаканъ … ледяная чаша | "a drinking glass", literally "ice cup"; a Chukchee coinage for a foreign object | "стаканъ — тен … -ко́јӈын (ледяная" (1-091), the compound set across a line with its hyphen opening the next; its pieces are ruled ckt |
| рэ́wкут-кі́lвэј | ckt | ratified |  | важеночій праздникъ | "the reindeer cows' festival"; the second antler festival, late April or early May, when the cows shed their antlers | "второй праздникъ рэ́wкут … -кі́lвэј «важеночій" (1-147), the compound set across a line with its hyphen opening the next; its pieces are ruled ckt |
| ве́lын-рыlђы́łыӈын | ckt | ratified |  | «палецъ для надѣванія наперстка», т. е. указательный палецъ | "the finger for putting on a thimble", i.e. the index finger | "боковой отростокъ». ве́lын … -рыlђы́łыӈын «палецъ" (1-153), the compound set across a line with its hyphen opening the next; its pieces are ruled ckt |
| вэ̀lв-эјӈэ́ркын | ckt | ratified |  | «каркать» (по вороньему) | "to caw" (as a raven does) | "животныхъ; напр. вэ̀lв … -эјӈэ́ркын «каркать»" (1-162), the compound set across a line with its hyphen opening the next; its pieces are ruled ckt |
| кэlі́lы-кӓ́ӈу | ckt | ratified |  | пестро-пѣгій | "motley-piebald", a mixed reindeer coat colour, counted a smart one | "также смѣшанный кэlі́lы … -кӓ́ӈу «пестро-пѣгій»" (1-176), the compound set across a line with its hyphen opening the next; its pieces are ruled ckt |
| Аӈаӈ-ва́ырђын | ckt | ratified | Аӈа̀ӈ-ва́ырђын |  |  | "беретъ. Разсердился Аӈаӈ … -ва́ырђын (божественное" (1-222), the compound set across a line with its hyphen opening the next; its pieces are ruled ckt |
| Чек-а́lва-ва́lын | ckt | ratified |  | Какъ это странно! | "How strange this is!"; a neighbour exclaims it as a caravan comes into sight | "еще смотритъ. «Чек … -а́lва-ва́lын¹)! Кажется," (1-302), the compound set across a line with its hyphen opening the next; its pieces are ruled ckt |
| та-пөпө-прарамы́ӈыlеты | ckt | ratified |  |  | a word of the Chukchi original of a tale's line "Take the live one to the husband, the dead father, the root-salamata man"; not glossed word by word | "єłыђэ́ты папааlе́ты та-пөпө … -прарамы́ӈыlеты. " (1-363), the compound set across a line with its hyphen opening the next; its pieces are ruled ckt |
