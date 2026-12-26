# Line-end hyphens: the editor's rulings

A hyphen at a line end the corpus cannot decide — it sets neither spelling away
from a line end, or both. The scan cannot decide it either: the hyphen stands at
the line end by definition. So the ruling is about the word, matched without
regard to case, and holds wherever the word breaks — on a page, in a caption, at
a page turn. Read by `harness/rulings.py`, before the corpus counts and before
the refusal of any token carrying the Tier-1 notation: that refusal keeps a
count from deciding a hyphen inside a native form, and a row here is not a
count. A ruling on a word holds for it with an ending the print attached
(`Kereˊt-kun` for `Kereˊt-kun’s`).

| token | ruling | note |
|---|---|---|
| fore-head | close | the book closes it 16 to 1 |
| fore-stays | close | forestays is a word, and the book closes fore-head 16 to 1 |
| sea-coast | close | the book closes it 17 to 1 |
| дан-нымъ | close | Russian даннымъ, broken by syllable |
| êwg̣anvaˊ-tɪrg̣ɪn | close | vaˊtɪrg̣ɪn is one word, so the hyphen is the compositor's (the editor, 2026-12-24) |
| viˊn˙-vɪtkurkɪn | close | the compositor's hyphen; the page sets viˊn˙vᴇ closed two lines on (the editor, 2026-12-24) |
| American-Eskimo | keep |  |
| Karaˊtko-vaˊɪrg̣ɪn | keep | vaˊɪrg̣ɪn is a word, so the hyphen is the word's (the editor, 2026-12-24) |
| beacon-lamp | keep |  |
| boat-crews | keep |  |
| call-words | keep |  |
| cross-section | keep |  |
| deaf-mute | keep |  |
| decoy-animal | keep |  |
| dog-excrement | keep |  |
| door-keepers | keep | the book hyphenates most such compounds |
| double-scores | keep |  |
| double-wooded | keep |  |
| drop-net | keep |  |
| elk-hide | keep |  |
| entrance-room | keep |  |
| ever-moving | keep |  |
| family-connection | keep |  |
| fire-board | keep | the book hyphenates it 19 to 1 |
| fire-weed | keep | the book hyphenates most such compounds |
| fishing-villages | keep |  |
| fleet-footed | keep |  |
| foot-racing | keep |  |
| forest-owner | keep |  |
| fox-spirit | keep |  |
| Frozen-Carcass | keep |  |
| fur-seal | keep |  |
| Goose-Woman | keep |  |
| ground-bones | keep |  |
| half-putrid | keep |  |
| house-mates | keep | the book hyphenates it 15 to 7 |
| kettle-shaped | keep |  |
| killer-whales | keep | the book hyphenates it 10 to 1 |
| lamp-support | keep |  |
| light-gray | keep | 1-100's colour list, a question only once `ocr split` parted its merged line |
| long-continued | keep |  |
| long-lashed | keep |  |
| louse-catcher | keep |  |
| mammoth-tusks | keep |  |
| many-branched | keep |  |
| much-dreaded | keep |  |
| net-catch | keep |  |
| nimble-footed | keep |  |
| non-commissioned | keep |  |
| oil-drippings | keep |  |
| old-fashioned | keep |  |
| paddle-blade | keep |  |
| panic-stricken | keep |  |
| pasture-ground | keep |  |
| poplar-wood | keep |  |
| powder-measure | keep |  |
| powder-meat | keep |  |
| reindeer-bone | keep |  |
| reindeer-course | keep |  |
| reindeer-fawn | keep |  |
| reindeer-halters | keep |  |
| reindeer-harness | keep |  |
| Reindeer-Koryak | keep |  |
| releasing-string | keep |  |
| Russian-German | keep |  |
| Seal-drags | keep |  |
| seaweed-spirit | keep |  |
| second-cousin | keep |  |
| sheet-lead | keep |  |
| Shooting-stars | keep |  |
| skin-scrapers | keep |  |
| slaughtering-purposes | keep |  |
| smoke-drying | keep |  |
| Snotty-Nosed | keep |  |
| snowshoe-runners | keep |  |
| spear-like | keep |  |
| spring-time | keep | a tie, 3 to 3; kept as winter-time is, 14 to 1 |
| square-shaped | keep |  |
| stone-hammer | keep |  |
| sweat-baths | keep |  |
| The-quite-Black-One | keep |  |
| thimble-guard | keep |  |
| three-fourths | keep |  |
| trade-acquaintances | keep |  |
| trade-relations | keep |  |
| tree-ladder | keep |  |
| trinket-box | keep |  |
| two-sided | keep |  |
| verb-form | keep |  |
| Walking-around-Woman | keep |  |
| walrus-skins | keep |  |
| were-geld | keep | the book never closes it |
| widow-children | keep |  |
| wife-companions | keep |  |
| willow-bushes | keep |  |
| wing-bone | keep |  |
| winter-time | keep | the book hyphenates it 14 to 1 |
| Čeˊñetɪm | join | 3-028 l16–17 sets «Čeˊñet» / «ɪm» with no hyphen at the break: the word is closed (the editor, 2026-12-25) |
| Peˊqul-ñeiˊ | keep | 2-026 breaks it at «Peˊqul-» / «ñeiˊ»; 1-047 sets Peˊqul-ñei with the hyphen mid-line, so it is the word's (the editor, 2026-12-25) |
| birth-water | keep | broken by the turn 1-250 / 1-251 (the editor, 2026-12-26) |
| down-[stream | keep | broken by the turn 2-047 / 2-048; 2-047 sets it with the hyphen mid-line (the editor, 2026-12-26) |
| shoulder-blade | keep | broken by the turn 2-218 / 2-219 (the editor, 2026-12-26) |
| freedom-loving | keep | broken by the turn 3-177 / 3-178 (the editor, 2026-12-26) |
| notaˊs˙qa-vaˊ-ɪrg̣ɪn | close | broken on 2-031; printed whole on 2-031, 2-104 (the editor, 2026-12-26) |
| Kereˊt-kun | close | broken on 2-045; printed whole on 1-317, 2-015, 2-042, 2-043 and 15 more (the editor, 2026-12-26) |
| ok-kaˊ-mak | close | broken on 2-067; printed whole on 2-067, 2-140 (the editor, 2026-12-26) |
| wuiˊ-wun | close | broken on 3-116; printed whole on 3-116 (the editor, 2026-12-26) |
| Qailoˊ-qɪm | close | broken on 3-130; printed whole on 3-011 (the editor, 2026-12-26) |
| Tɪˊnmɪ-qoˊya-yo-yêˊᵋḷhɪn | keep | broken on 1-033; Lhê-qoˊya-yo-…, the next month in the same sentence, prints this hyphen inside the line (the editor, 2026-12-26) |
| Lhê-qoˊya-yo-yêˊᵋḷhɪn | keep | broken on 1-033; Tɪˊnmɪ-qoˊya-yo-… prints this hyphen inside the line; other months too (Om-yêˊᵋlhɪn, 1-073) (the editor, 2026-12-26) |
| Tor-waˊwaq | keep | broken on 1-101; weaker: waˊwaq is a word by itself, 1-099, and has the compound waˊwa-qor (the editor, 2026-12-26) |
| nuˊte-eˊčen | keep | broken on 1-256; Nuˊte-ñeˊut, 2-245; Nuteˊ-pɪˊnmɪn, 1-052 (the editor, 2026-12-26) |
| uˊttɪ-miˊlhɪmil | keep | broken on 1-295; uˊttɪ-ñew and uˊttɪ-leˊut, 2-082; keˊwe-miˊlhɪmil, 1-297 (the editor, 2026-12-26) |
| Äᵋlqeˊp-eˊñer | keep | broken on 2-033; three other stars on the same page: Iluˊk-eˊñer, Iluˊkälin-eˊñer, Unp-eˊñer (the editor, 2026-12-26) |
| ni-ruˊltᴀ-qin | keep | broken on 2-033; its second hyphen is printed inside the line; the adjective nɪ-nqeˊw-qin, 2-245, is taken apart the same way (the editor, 2026-12-26) |
| Aru-veˊyem | keep | broken on 2-039; Yaᵋ-veˊyem, the next river in the same sentence (the editor, 2026-12-26) |
| Kêrg̣-añaˊʟɪñɪn | keep | broken on 2-040; weaker: keˊrg̣ɪ-pčeˊkɪt, 1-320, has a hyphen after a similar first part (the editor, 2026-12-26) |
| Wolvaˊᵋ-laˊul | keep | broken on 2-045; ottaˊᵋ-laˊul, 2-082; melhaˊᵋ-laˊul, 2-078; and others (the editor, 2026-12-26) |
| G̣ɪrg̣oˊr-raˊmkin | keep | broken on 2-057; Tñaˊɪrg̣ɪ-raˊmkɪn, in the same sentence; g̣ɪʟ̣oˊta-raˊmkɪn, 1-055 (the editor, 2026-12-26) |
| kaˊmak-luˊᵋu | keep | broken on 2-067; weaker: kaˊmak is a word by itself; Ok-kaˊmak has a hyphen, 2-067 (the editor, 2026-12-26) |
| ott-oraˊwêʟ̣an | keep | broken on 2-082; weaker: ottaˊᵋ-laˊul, in the same sentence, has a hyphen after a similar first part (the editor, 2026-12-26) |
| ᴇnnaˊn-hɪˊthɪlɪñkɪ | keep | broken on 3-006; ᴇnnaˊn-yɪˊnlɪt, 2-075; ᴇnnaˊn-yɪˊnlaᵋt, 3-004 (the editor, 2026-12-26) |
| Aˊtal-Taˊn˙ñɪn | keep | broken on 3-125; Aˊtal-taˊn˙ñɪtan, 1-039 (the editor, 2026-12-26) |
| Tŭmg̣-aˊlvalag̣ | keep | broken on 3-129; Tŭmñ-aˊlvalag̣, 3-076 (the editor, 2026-12-26) |
| nose-tip | keep | printed so inside a line on the same page, 1-101 (the editor, 2026-12-26) |
| Ice-Scoop | keep | ice-scoop; broken in a caption, 1-191 (the editor, 2026-12-26) |
| Foot-Racer | keep | foot-racers; broken in a caption, 1-340 (the editor, 2026-12-26) |
| Ground-Spirit | keep | ground-spirits; broken in a caption, 2-019 (the editor, 2026-12-26) |
