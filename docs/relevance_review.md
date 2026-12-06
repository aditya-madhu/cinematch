# Exploratory recommendation relevance review

**Review type:** qualitative metadata inspection by a separate automated review agent. This is an exploratory editorial review, not feedback from people who watched the films, a blind assessment, a held-out experiment, or a measure of user-preference accuracy.

## Material inspected

- All 20 query examples and their five content-model results in [`data/evaluation.json`](../data/evaluation.json): **100 recommendation judgments**.
- The complete stored `overview`, `genres`, `cast`, and `directors` fields, plus title, year, and language, for each query and result in [`data/movies.parquet`](../data/movies.parquet). The decisions below do not simply repeat the model’s shared-term explanations or similarity scores.
- No films were watched, and no real users supplied preferences. Cross-language recommendations were not penalized merely for being in another language. Incomplete synopses constrain the confidence of a judgment.
- The baseline’s top-five lists were not comprehensively labeled in this review. Therefore this document does not establish that the content model outperforms the baseline.

Evaluation snapshot: `2026-12-06T13:27:32.164492+00:00`. The review concerns the unfiltered top-five content-model lists in that snapshot.

- Evaluation JSON SHA-256: `ae36f5935d1b52d69a0568a32fb9f1d07e907b089837768bcbd03f5ffc14cab8`
- Catalogue Parquet SHA-256: `1574a2741803e36e82e69a01ca3b214242f6574986d6c8e4fb0d365dd8dce1b3`

## Judgment rubric

| Label | Meaning |
| --- | --- |
| **Strong** | The stored metadata supports a substantial connection in central premise, subject, or relevant creative continuity; shared genre alone is insufficient. |
| **Partial** | There is a plausible but broad or incomplete connection; a central motive, perspective, format, or theme differs, or the synopsis is too sparse for confidence. |
| **Weak** | The apparent link is generic wording, an entity/metaphor collision, or broad genre/medium overlap with little support from the actual story. |

These labels concern similarity evidence, not film quality, moral worth, age suitability, or whether a particular person would enjoy the recommendation. Strong similarity can also have low novelty when the result is a sequel, compilation, or another adaptation.

## Findings

The descriptive tally is **34 strong, 47 partial, and 19 weak judgments**. This deliberately selected, post-inspection sample is not representative enough to turn those counts into an accuracy or satisfaction estimate.

**Clear strengths.** Family fantasy for *Spirited Away*, franchise continuity for *The Godfather*, social-crime settings for *City of God*, investigative horror for *Who Saw Her Die?*, and director/psychological-drama continuity for *Envy* provide useful, understandable clusters. Good cross-language matches occur when the synopsis contains a specific premise: youth crime in a slum, a girl rescuing family in a magical world, or a stolen-diamond plot.

**Recurring limitations.** Broad tags such as Drama or Animation can produce lists with little story similarity. Lexical overlap can mistake metaphors, character names, or incidental wording for a theme. Non-plot production history can contaminate matching. Short or non-English overviews can reduce the available story signal. Separate title IDs also do not guarantee a new viewing experience: compilations, stage recordings, and alternate adaptations can appear.

### Concrete failure cases

| Query → result | What went wrong in the metadata |
| --- | --- |
| Amélie → Kattappanayile Rithwik Roshan | Being the “star” of one’s own romance is confused with literally aspiring to movie stardom. |
| This Crazy Heart → My Name Is Lenny | Two unrelated people named Lenny create a strong-looking lexical connection. |
| Victim → Harano Sur | The Roma ethnic group is confused with a character whose first name is Roma. |
| Seven Samurai → Rudra Thandavam | Protecting a village is confused with wording from the Protection of Civil Rights legal framework. |
| Münchhausen → Courage & Stupidity | A synopsis containing production history is matched to a story about making a film. |
| Parasite → Grudge | “Entangled” and “incident” overlap without the class/family-infiltration premise. |
| K-On! The Movie → Flushed Away | A London destination and general animation genres do not establish a school-music story connection. |

## Per-query overview

| Query | Strong | Partial | Weak |
| --- | ---: | ---: | ---: |
| Inception (2010) | 0 | 4 | 1 |
| Spirited Away (2001) | 5 | 0 | 0 |
| 3 Idiots (2009) | 3 | 1 | 1 |
| Parasite (2019) | 1 | 2 | 2 |
| Amélie (2001) | 0 | 3 | 2 |
| City of God (2002) | 2 | 3 | 0 |
| Seven Samurai (1954) | 2 | 2 | 1 |
| The Godfather (1972) | 5 | 0 | 0 |
| Who Saw Her Die? (1972) | 3 | 2 | 0 |
| Honeymoon with My Mother (2022) | 1 | 4 | 0 |
| This Crazy Heart (2017) | 1 | 1 | 3 |
| The Cameraman's Revenge (1912) | 0 | 2 | 3 |
| Have You Ever Seen Fireflies? (2021) | 1 | 4 | 0 |
| Kuruvi (2008) | 3 | 1 | 1 |
| Münchhausen (1943) | 1 | 3 | 1 |
| Death in the Garden (1956) | 1 | 4 | 0 |
| Almost Human (1974) | 1 | 3 | 1 |
| Envy (2009) | 2 | 3 | 0 |
| K-On! The Movie (2011) | 2 | 2 | 1 |
| Victim (2022) | 0 | 3 | 2 |

## Individual judgments

Results retain their recorded rank. A low-ranked strong match is still judged strong; the label does not endorse the ranking order.

### 1. Inception (2010)

**Seed focus:** A team infiltrates dreams for corporate espionage; the distinctive connection is the mind/dream mechanism, not action alone.

| Rank | Recommendation | Judgment | Metadata-based reason |
| ---: | --- | --- | --- |
| 1 | Cyborg 2 (1993) | **Partial** | Corporate espionage and science-fiction action are relevant, but the cyborg assassination plot does not capture the dream-heist mechanism. |
| 2 | The Call Up (2016) | **Partial** | A dangerous constructed reality gives a plausible connection; a virtual combat game differs from subconscious infiltration and a heist. |
| 3 | Transformers: Revenge of the Fallen (2009) | **Weak** | Shared action/science-fiction genres and a targeted protagonist offer little evidence of the distinctive dream or espionage story. |
| 4 | The Matrix Resurrections (2021) | **Partial** | Unreliable memories and returning to an unusual reality are promising; the very short stored synopsis limits a stronger judgment. |
| 5 | Mission: Impossible - Rogue Nation (2015) | **Partial** | An exceptional covert mission and action-adventure framing overlap, but the stored plot lacks the seed’s mind-based science fiction. |

### 2. Spirited Away (2001)

**Seed focus:** A young girl enters a spirit world and must rescue her transformed family.

| Rank | Recommendation | Judgment | Metadata-based reason |
| ---: | --- | --- | --- |
| 1 | My Neighbor Totoro (1988) | **Strong** | The same director, children encountering spirits, and family rescue concerns support a substantial match. |
| 2 | Ponyo (2008) | **Strong** | The same director and child-centered magical transformation give more than a shared animation genre. |
| 3 | The Snow Queen (2012) | **Strong** | A girl’s journey to rescue her brother through a magical world is a clear story-level parallel. |
| 4 | The Wonderland (2019) | **Strong** | An initially insecure girl enters an unfamiliar magical world and takes on a consequential mission. |
| 5 | Mary and The Witch's Flower (2017) | **Strong** | A young girl discovers a mysterious supernatural world; the family-fantasy animation framing is consistent. |

### 3. 3 Idiots (2009)

**Seed focus:** An unconventional student and his friends challenge a rigid educational institution.

| Rank | Recommendation | Judgment | Metadata-based reason |
| ---: | --- | --- | --- |
| 1 | Munna Bhai M.B.B.S. (2003) | **Strong** | The same director and Boman Irani accompany a comedy-drama about entering medical education and challenging expectations. |
| 2 | Rockford (1999) | **Strong** | An Indian student’s adjustment to a strict school directly parallels the institutional pressure and education setting. |
| 3 | Brad's Status (2017) | **Partial** | University aspirations and comparisons with former friends connect to achievement anxiety, but the focus is a middle-aged parent. |
| 4 | Contra (2020) | **Strong** | A student and an intolerant professor clash inside a university; education and authority are substantive shared concerns. |
| 5 | Roommates (1995) | **Weak** | An elderly man living with his grandson is a different family story; the shared “lives upside-down” wording is uninformative. |

### 4. Parasite (2019)

**Seed focus:** An unemployed family becomes entangled with a wealthy household; family intrusion and class relations are central.

| Rank | Recommendation | Judgment | Metadata-based reason |
| ---: | --- | --- | --- |
| 1 | Grudge (2021) | **Weak** | A police-chief intrigue lacks the family/class premise; “entangled” and “incident” are generic plot language. |
| 2 | Hallam Foe (2007) | **Partial** | Spying, concealed family troubles, and mixed comedy/thriller genres offer an adjacent connection, but the central motivation differs. |
| 3 | Super Deluxe (2019) | **Partial** | Interlocking family crises and the same dark genre mix are plausible; the synopsis does not establish the class/infiltration premise. |
| 4 | Sensitive Floor (2014) | **Weak** | An incident involving a wife’s corpse is not the same family/class story; “unexpected incident” alone is a weak connection. |
| 5 | Being Cyrus (2005) | **Strong** | A strange newcomer enters a troubled household and exposes its dysfunction, supported by the same comedy/drama/thriller mix. |

### 5. Amélie (2001)

**Seed focus:** A shy Parisian helps others and gradually participates in her own romance.

| Rank | Recommendation | Judgment | Metadata-based reason |
| ---: | --- | --- | --- |
| 1 | Sohreyan Da Pind Aa Gaya (2022) | **Partial** | Matchmaking and romantic misunderstanding overlap, but this is an arranged-match mix-up rather than an introvert’s altruistic journey. |
| 2 | The Art of Love (2011) | **Partial** | Parisian romantic relationships are relevant, although the brief anthology synopsis provides little support for the seed’s distinctive perspective. |
| 3 | Kattappanayile Rithwik Roshan (2016) | **Weak** | Literally pursuing movie stardom is unrelated to becoming the “star” of one’s own love story: a clear metaphor collision. |
| 4 | The Grand Manoeuvre (1955) | **Partial** | Unexpected romance in a French setting is adjacent, but a boastful seduction wager contrasts with the seed’s shy benevolence. |
| 5 | Mission Pays Basque (2017) | **Weak** | A commercial takeover in the Basque Country shares a Parisian protagonist and romance/comedy tags, not the central helping-others premise. |

### 6. City of God (2002)

**Seed focus:** Children in Rio’s slums follow different paths into photography and organized crime.

| Rank | Recommendation | Judgment | Metadata-based reason |
| ---: | --- | --- | --- |
| 1 | Knock on Any Door (1949) | **Partial** | Slum poverty and crime are meaningful links, but a courtroom defense is a different narrative perspective. |
| 2 | Dead End (1937) | **Strong** | Urban slums, young street groups, and divergent criminal versus professional paths closely parallel the seed’s social structure. |
| 3 | The Young and the Damned (1950) | **Strong** | Young people in a Latin American slum are drawn into violence and crime; the coming-of-age context is substantial. |
| 4 | My Name Ain't Johnny (2008) | **Partial** | A young Rio drug dealer’s rise is relevant, but the explicitly middle-class background differs from the seed’s slum perspective. |
| 5 | Never Die Alone (2004) | **Partial** | A drug kingpin and turf conflict fit the crime setting; the short synopsis omits the childhood and social-development dimension. |

### 7. Seven Samurai (1954)

**Seed focus:** Samurai organize and train villagers to defend their community against bandits.

| Rank | Recommendation | Judgment | Metadata-based reason |
| ---: | --- | --- | --- |
| 1 | The Challenge (1982) | **Partial** | Samurai training plus shared actors support an adjacent match, but a modern American’s family-feud involvement is a different premise. |
| 2 | Goyokin (1969) | **Strong** | A samurai intervening to prevent a massacre closely matches protection against collective violence. |
| 3 | Sanjuro (1962) | **Strong** | The same director, several shared performers, and an experienced samurai guiding younger warriors support both creative and narrative continuity. |
| 4 | Rudra Thandavam (2021) | **Weak** | A modern police drug case is unrelated; “Protection of Civil Rights” terminology does not imply village-defense similarity. |
| 5 | Samurai Marathon (2019) | **Partial** | Feudal samurai prepare collectively for change, but a marathon and a disguised participant differ from defending a village. |

### 8. The Godfather (1972)

**Seed focus:** A crime-family succession and retaliatory violence unfold around Vito and Michael Corleone.

| Rank | Recommendation | Judgment | Metadata-based reason |
| ---: | --- | --- | --- |
| 1 | The Godfather Part II (1974) | **Strong** | Direct continuation of the same family, characters, director, and organized-crime saga. |
| 2 | The Godfather Trilogy: 1901-1980 (1992) | **Strong** | The same family saga and creators are maximally relevant, but this chronological compilation reuses material and offers limited novelty. |
| 3 | The Godfather Part III (1990) | **Strong** | Direct continuation of Michael Corleone’s family and criminal legacy, with the same director and returning cast. |
| 4 | The Valachi Papers (1972) | **Strong** | Mafia leadership, a threatened insider, and the code of silence are concrete organized-crime parallels. |
| 5 | Mob Town (2019) | **Strong** | An organized-crime summit involving Vito Genovese in 1950s New York gives a strong historical and thematic connection. |

### 9. Who Saw Her Die? (1972)

**Seed focus:** A child’s murder leads her parents into an escalating, dangerous investigation.

| Rank | Recommendation | Judgment | Metadata-based reason |
| ---: | --- | --- | --- |
| 1 | The Iguana with the Tongue of Fire (1971) | **Strong** | A family-centered suspect network, repeated murders, and an unofficial investigation closely match the seed’s escalating mystery. |
| 2 | Taste of Fear (1961) | **Partial** | A daughter confronting a family member’s apparent death is relevant, but the confined estate mystery has a different investigative setup. |
| 3 | Hellraiser: Inferno (2000) | **Partial** | A murder investigation and disturbing horror overlap; the police perspective and strange-world framing differ from the parents’ search. |
| 4 | Trauma (1993) | **Strong** | Family murders lead amateur investigators toward a past connection while more victims are endangered: a strong plot parallel. |
| 5 | The Nameless (1999) | **Strong** | A mother investigates her daughter’s supposed murder years later, with continuing danger and mysterious clues. |

### 10. Honeymoon with My Mother (2022)

**Seed focus:** A jilted young man takes his mother on the honeymoon, creating an intergenerational travel comedy.

| Rank | Recommendation | Judgment | Metadata-based reason |
| ---: | --- | --- | --- |
| 1 | High Rise Life – The Movie (2012) | **Partial** | A reluctant group holiday is a relevant travel-comedy setting, but the friends’ deceptive organizer differs from the mother-son relationship. |
| 2 | Frau Ella (2013) | **Strong** | A young man traveling with an older woman is a clear intergenerational road-comedy parallel. |
| 3 | Trouble on Wheels (2015) | **Partial** | A personal crisis prompts a comic road journey, although the rescue objective differs from an unwanted honeymoon companion. |
| 4 | Les Francis (2014) | **Partial** | The synopsis establishes a travel comedy, but is too brief to support the relationship or tone beyond that broad link. |
| 5 | When Mom Is Away (2019) | **Partial** | A mother’s holiday and family-role disruption connect, but the story follows the father at home rather than the traveling pair. |

### 11. This Crazy Heart (2017)

**Seed focus:** An adult befriends and cares for a teenage boy with heart disease, trying to fulfill his wishes.

| Rank | Recommendation | Judgment | Metadata-based reason |
| ---: | --- | --- | --- |
| 1 | AYA (2016) | **Partial** | A child fulfilling a loved one’s wish offers an emotional connection, but mine work and a mother’s last wish differ from the caregiving-friendship premise. |
| 2 | The King (2002) | **Weak** | An ex-prisoner’s village reintegration has no clear connection to caring for an ill teenager. |
| 3 | 1 Litre of Tears (2005) | **Strong** | A fifteen-year-old coping with a serious disease and family support is a direct subject-level match. |
| 4 | My Name Is Lenny (2017) | **Weak** | The shared character name Lenny links an unrelated fighter biography to the seed: a named-person collision. |
| 5 | Break Every Chain (2021) | **Weak** | An adult’s addiction, bereavement, and religious redemption are broad drama themes, not the specific caregiving friendship. |

### 12. The Cameraman's Revenge (1912)

**Seed focus:** An early animated beetle domestic-revenge story uses filming to expose infidelity.

| Rank | Recommendation | Judgment | Metadata-based reason |
| ---: | --- | --- | --- |
| 1 | Superman 75 (2013) | **Weak** | Animation is the main commonality; a superhero anniversary short lacks the domestic revenge or early-film perspective. |
| 2 | The Penguins of Madagascar (2009) | **Weak** | The synopsis identifies an animated series compilation but supplies no meaningful adultery, revenge, or filmmaking connection. |
| 3 | A Colour Box (1935) | **Partial** | Early experimental animation is a useful historical connection, although abstract music-driven shapes differ from the seed’s narrative insect animation. |
| 4 | Rhythm 21 (1921) | **Partial** | Another early animation experiment may interest a film-history viewer, but abstract shapes do not share the domestic narrative. |
| 5 | Elections (1994) | **Weak** | A political-election animation shares the medium; the synopsis gives no distinctive relationship or revenge link. |

### 13. Have You Ever Seen Fireflies? (2021)

**Seed focus:** An unconventional prodigy’s life unfolds through loneliness, love, loss, and social/political change.

| Rank | Recommendation | Judgment | Metadata-based reason |
| ---: | --- | --- | --- |
| 1 | Have You Ever Seen Fireflies? - Theatre Play (1999) | **Strong** | The same protagonist and life story appear in the stage version; highly relevant, with a clear format and novelty tradeoff. |
| 2 | Stealing Cars (2016) | **Partial** | A rebellious young person facing institutions is adjacent, but the juvenile-court focus differs from a life across political change. |
| 3 | It's Not Me, I Swear! (2008) | **Partial** | A mischievous child negotiating family problems and young love offers a coming-of-age link, without the prodigy/political dimension. |
| 4 | The Beach Bum (2019) | **Partial** | An irreverent outsider’s misadventures overlap in characterization, but the adult stoner comedy lacks the broader life-history context. |
| 5 | Wildflower (2023) | **Partial** | A girl’s life from childhood to graduation and an unconventional family provide a reasonable developmental link, with different social concerns. |

### 14. Kuruvi (2008)

**Seed focus:** A son’s search for his missing father becomes entangled with a stolen diamond and the villain’s family.

| Rank | Recommendation | Judgment | Metadata-based reason |
| ---: | --- | --- | --- |
| 1 | 11 Harrowhouse (1974) | **Strong** | A stolen diamond draws the protagonist into a dangerous heist, supported by action/comedy/drama overlap. |
| 2 | Fool N Final (2007) | **Strong** | The search for a stolen diamond among criminals gives a concrete plot objective, not just shared action/comedy labels. |
| 3 | I-4: Loufa kai apallagi (2008) | **Weak** | The Greek synopsis concerns conscripts seeking military exemptions and an island exercise; no diamond or missing-parent connection is apparent. |
| 4 | Dhool (2003) | **Strong** | The same director, shared performer Vivek, and Tamil action/drama/romance framing support creative continuity; its environmental mission differs. |
| 5 | Bujjigaadu: Made in Chennai (2008) | **Partial** | Shared performer Trisha Krishnan and action/romance framing are relevant, but a childhood romantic reunion differs from a father-and-diamond search. |

### 15. Münchhausen (1943)

**Seed focus:** Baron Münchhausen’s fantastical eighteenth-century tall tales; the stored overview also contains substantial production history.

| Rank | Recommendation | Judgment | Metadata-based reason |
| ---: | --- | --- | --- |
| 1 | Courage & Stupidity (2005) | **Weak** | A director repairing a broken movie prop matches the source’s production-history wording rather than the Baron’s adventure story. |
| 2 | A spasso nel tempo - L'avventura continua (1997) | **Partial** | Comic impossible journeys across eras are adjacent to fantastical tall tales, though the time-machine premise is different. |
| 3 | Dream of a Rarebit Fiend (1906) | **Partial** | Spectacular comic hallucinations provide a fantasy connection; the short dream narrative differs from the Baron’s episodic adventures. |
| 4 | The Very Same Munchhausen (1979) | **Strong** | Another portrait of the same Baron and his extraordinary stories is a direct subject match. |
| 5 | Cineman (2009) | **Partial** | Impossible journeys through fictional worlds provide some fantasy overlap; film-related wording in the seed may overstate the connection. |

### 16. Death in the Garden (1956)

**Seed focus:** Amazonian diamond prospectors revolt against a violent government crackdown.

| Rank | Recommendation | Judgment | Metadata-based reason |
| ---: | --- | --- | --- |
| 1 | Medicine Man (1992) | **Partial** | An Amazon setting and threatened resource environment overlap, but scientific research and romance differ from a political revolt. |
| 2 | Embrace of the Serpent (2015) | **Partial** | Amazon exploration and encounters with outsiders are relevant; the synopsis centers on healing and relationships rather than prospectors’ resistance. |
| 3 | Green Mansions (1959) | **Strong** | Political upheaval drives a protagonist into the Amazon, offering a concrete political-danger and rainforest-adventure link. |
| 4 | Back from Eternity (1956) | **Partial** | An ensemble in a dangerous remote South American jungle is adjacent, but an air-crash survival story has a different cause and conflict. |
| 5 | Fitzcarraldo (1982) | **Partial** | Resource extraction and an ambitious Amazon expedition are substantial setting/motivation links, without the seed’s crackdown and revolt. |

### 17. Almost Human (1974)

**Seed focus:** A violent criminal escalates his activities into kidnapping a wealthy man’s daughter for greater profit.

| Rank | Recommendation | Judgment | Metadata-based reason |
| ---: | --- | --- | --- |
| 1 | Stuck (2007) | **Weak** | An accidental hit-and-run and its consequences differ from deliberate profit-seeking kidnapping; shared crime verbs are insufficient. |
| 2 | Reasonable Doubt (2014) | **Partial** | An offender evading responsibility and a dangerous criminal investigation fit the thriller area, but the legal-pursuit perspective differs. |
| 3 | Valimai (2022) | **Partial** | Robberies, murders, and a family used as criminal pawns offer relevant danger, although the protagonist is a police officer. |
| 4 | Blood and Wine (1996) | **Partial** | Financially motivated crime and escalating personal complications are adjacent, but the heist and marriage conflict replace the kidnapping premise. |
| 5 | Paanch (2003) | **Strong** | A planned kidnapping turns fatal, closely matching the seed’s criminal escalation and abduction-centered thriller. |

### 18. Envy (2009)

**Seed focus:** A woman’s revelation of her sister-in-law’s affair sets off destructive consequences inside a Turkish family.

| Rank | Recommendation | Judgment | Metadata-based reason |
| ---: | --- | --- | --- |
| 1 | Inside (2012) | **Strong** | The same director and two prominent shared cast members reinforce a psychologically dark drama of resentment and social exclusion. |
| 2 | The Confession (2001) | **Strong** | The same director examines suspected marital infidelity and fear of confrontation: a very close central conflict. |
| 3 | Fate (2001) | **Partial** | The same director and a shared actor provide creative continuity, but the synopsis centers on existential passivity rather than an affair. |
| 4 | The Small Town (1997) | **Partial** | Turkish small-town family relationships overlap, but a child’s seasonal perspective differs from adult sexual jealousy and retaliation. |
| 5 | Innocence (1997) | **Partial** | The same director, a shared performer, and disruptive family relationships are relevant; the brief synopsis does not establish the affair dynamic. |

### 19. K-On! The Movie (2011)

**Seed focus:** A school music club’s friends take a trip to London as graduation approaches.

| Rank | Recommendation | Judgment | Metadata-based reason |
| ---: | --- | --- | --- |
| 1 | Tamako Love Story (2014) | **Strong** | The same director and a Japanese animated school-club story about graduation and changing relationships provide a strong match. |
| 2 | Good Kids (2016) | **Partial** | Four friends redefining themselves after graduation is a clear life-stage link, without the animation, music, or travel dimensions. |
| 3 | 3 Idiotas (2017) | **Partial** | A student friendship group, graduation, and a shared journey overlap, but the missing-classmate search has a different objective. |
| 4 | Flushed Away (2006) | **Weak** | London and broad family-animation tags connect a sewer-rodent adventure to a school-band trip without a meaningful story parallel. |
| 5 | My Little Pony: Equestria Girls - Rainbow Rocks (2014) | **Strong** | Animated school friends making music together share the seed’s musical ensemble and friendship focus, despite a different setting. |

### 20. Victim (2022)

**Seed focus:** An immigrant mother’s son is attacked, Roma neighbors are blamed, and a different truth threatens the public narrative.

| Rank | Recommendation | Judgment | Metadata-based reason |
| ---: | --- | --- | --- |
| 1 | Cry, the Beloved Country (1995) | **Partial** | A parent’s search for a son around an urban crime offers a family/social-drama link, but the alleged perpetrator/victim roles differ. |
| 2 | Breathing (2011) | **Weak** | An incarcerated man accepting guilt lacks the immigrant-family and collective-blame premise; “crime committed” is generic overlap. |
| 3 | Roof to Roof (2001) | **Partial** | An immigrant single parent under family and economic pressure is relevant, but the synopsis lacks the accusation and public-response conflict. |
| 4 | A Doll's House (1973) | **Partial** | A woman’s concealed truth and its social/family consequences are adjacent, but marital blackmail differs from racialized public blame. |
| 5 | Harano Sur (1957) | **Weak** | Roma is a doctor’s personal name in an amnesia romance, not the ethnic group in the seed: a clear entity-meaning collision. |

## Product and evaluation recommendations

1. **Use an understandable initial example.** *Spirited Away* is a defensible default demonstration; its five results have clear metadata support without requiring a user to interpret obscure lexical links. *The Godfather* also works, but its compilation/sequel concentration should not be presented as diverse discovery. Keep the weak examples and this review visible rather than selecting only favorable examples for claims.
2. **Describe the feature as metadata-based matching.** Show the actual movie synopsis and the supported shared genres/creators. A similarity value is not a probability of enjoyment or confidence that the films have the same story.
3. **Keep preference filters visible.** Language, genre, runtime, and year filters let a viewer express constraints. Rating/vote filters can help browsing but cannot repair a wrong semantic connection such as the two meanings of Roma.
4. **Acknowledge mixed catalogue formats.** The source has no reliable title-type field. Results include a Godfather compilation and a recorded Fireflies stage play; the broader catalogue/baseline also contains television-derived entries. Do not claim that every record is a distinct theatrically released feature film. Enrichment with a verified title-type field would be a future improvement.
5. **Treat semantic improvements as a new experiment.** Context-aware text representations, better handling of proper names/metaphors, clearer separation of synopsis from production commentary, and multilingual text support are promising directions. Evaluate any change on additional, previously unreviewed queries; simply tuning these 20 examples would not demonstrate general improvement.
6. **Collect actual preference judgments before preference claims.** A later user study or independently labeled relevance set could support ranking metrics. This review supplies transparent examples and failure modes, not validated user-satisfaction labels.

No recommendation-engine parameters, catalogue records, or evaluation JSON were changed as part of this review. Its judgments apply only to the identified evaluation and catalogue snapshots.
