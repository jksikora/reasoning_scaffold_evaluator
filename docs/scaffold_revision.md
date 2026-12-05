# Rewizja scaffoldów po dodaniu sprzecznej informacji

## Pytanie badawcze i zakres

Czy minimalne wycofanie odwoływalnych hipotez pozwala przyjąć nową informację, przywrócić spójność i zachować wnioski niezwiązane z konfliktem? Punktem odniesienia jest samo dopisanie informacji i zgłoszenie konfliktu, bez naprawy istniejącej struktury.

Ten eksperyment referencyjny towarzyszy [pilotażowi LLM](orders_llm_pilot.md). Realizuje zalecenia z `komentarze.md`. Wejście stanowią gotowe, ustrukturyzowane założenia. Nie ma wywołań LLM, odczytywania wymagań z języka naturalnego ani generowania maszyny stanów. To osobny eksperyment względem historycznych B1/B2/M1/M2.

## Dlaczego historyczny pilotaż zawiódł

W `results/pilot_pelny_01` obydwa warianty scaffoldowe miały po 18/18 kroków `REJECTED` oraz po 12/12 przypadków Z zakończonych `SCAFFOLD_ERROR`. Żaden krok nie dotarł do generowania maszyny stanów. Źródłem były m.in. `modify` nieistniejących ID, brak poprawnego `source`, mieszanie sekcji A/R/D i prefiksów. Pierwsze M1 dla `access` próbowało dodać i modyfikować A1 w pustym scaffoldzie, oznaczając je jako wymagane z `source: null`.

Schemat zapewniał strukturę JSON, lecz nie zgodność identyfikatorów i odnośników. Takie błędy nie uruchamiały ponowienia. Odrzucenie zostawiało pusty scaffold, a następny krok powtarzał problem. Wyniki testów typu „brak zabronionego przejścia” na pustej maszynie nie świadczyły o poprawnej aktualizacji. Dodatkowo stary kod jedynie wykrywał konflikt i wycofywał zmianę — nie szukał minimalnej naprawy.

Przejście na większy dataset samo w sobie nie usuwa tych przyczyn. Najpierw izolujemy i weryfikujemy algorytm rewizji, eliminując zawodny etap tworzenia grafu przez LLM. Poprawność dawnej demonstracji z podstawionymi odpowiedziami nie była dowodem skuteczności rzeczywistego modelu.

## Formalizacja

Scaffold ma postać \(S=\langle C,A,R,\Gamma,D\rangle\).

- **C**: wspólny, typowany słownik. `capability` oznacza możliwość akcji w konkretnym stanie, np. `allow(ReadyToShip, ship)`. `condition` oznacza warunek w lokalnym scenariuszu polityk, a `milestone` osiągnięcie stanu w czasie. Kamieni milowych nie interpretujemy jako równoczesnych aktualnych stanów zamówienia.
- **A**: założenia z niezmiennym ID, statusem `required` lub `inferred` i ustrukturyzowaną treścią. `inferred` oznacza odwoływalną hipotezę, a nie twierdzenie logicznie wynikające z samych wymagań. Właściwe wyprowadzone wnioski należą do D.
- **R**: relacje wynikające z aktywnych założeń A. ID relacji jest ID jej założenia źródłowego. Usunięcie założenia-relacji usuwa krawędź; nie poprawiamy odnośników ani grafu niezależnie od źródeł.
- **Γ**: zdefiniowana niżej propagacja i kontrola spójności.
- **D**: fakty dodatnie/ujemne oraz domknięcia relacji requires i aktywnej precedes, wraz ze wszystkimi minimalnymi uzasadnieniami. D to wyniki konkretnego rachunku propagacji, nie deklaracja kompletnego rachunku wszystkich konsekwencji klasycznych.

Przykładowe założenia:

```json
{"id":"A1","status":"required","statement":{"type":"fact","node":"ship_ready","value":true}}
{"id":"A2","status":"inferred","statement":{"type":"requires","from":"ship_ready","to":"payment_confirmed"}}
```

### Semantyka relacji

`requires(x,y)` jest implikacją \(x\to y\). `excludes(x,y)` oznacza \(\neg(x\land y)\), symetrycznie. `precedes(x,y)` oznacza ścisłą kolejność kamieni milowych \(t_x<t_y\). Opcjonalne `when=p` aktywuje precedes po wyprowadzeniu dodatniego faktu p. To pozwala podawać wszystkie nowe zmiany jako fakty, zachowując istniejącą strukturę wariantu kontrolnego: dopisany fakt może uruchomić już zapisaną hipotezę o kolejności.

Brak wiedzy o p nie oznacza dowodu \(\neg p\). Sam zestaw `requires(x,y)` i `excludes(x,y)` jest spełnialny przy nieaktywnym x. Staje się konfliktowy, gdy x musi być prawdziwe. Wszystkie relacje kolejności bez `when` są aktywne bezwarunkowo.

Γ działa następująco:

1. Zapisuje podane dodatnie i ujemne fakty.
2. Propaguje dodatni fakt x przez requires(x,y), wyprowadzając y.
3. Z x i excludes(x,y) wyprowadza ujemny fakt y; analogicznie dla drugiego końca.
4. Aktywuje warunkowe relacje kolejności i wylicza domknięcia przechodnie requires oraz precedes.
5. Powtarza do punktu stałego. Konflikt to fakt wraz z jego zaprzeczeniem albo cykl aktywnej ścisłej kolejności.

Dla każdej konkluzji utrzymujemy wszystkie zbiory źródeł minimalne względem inkluzji. Alternatywna ścieżka dowodu nie znika po wycofaniu pierwszej. Rdzenie konfliktów są minimalnymi względem inkluzji zbiorami założeń prowadzącymi do sprzeczności. Nie należy mylić minimalności rdzenia z minimalną **liczebnością** naprawy.

W sprzecznym kandydacie propagacja nie stosuje zasady eksplozji: z jednego konfliktu nie wyprowadza dowolnej, niezwiązanej informacji. Sprzeczne fakty są jawnie oznaczone. Wniosek chroniony uznajemy za zachowany, jeśli ma dowód i nie ma dowiedzionego przeciwieństwa; dla ścisłej kolejności sprawdzamy też kierunek przeciwny.

Dla tego ograniczonego języka spójność jest równoważna istnieniu wartościowania spełniającego fakty, implikacje i wykluczenia oraz porządku spełniającego aktywne precedes. Najmniejszy zbiór dodatnich faktów daje model, gdy Γ nie wykrywa konfliktu: nieustalone atomy można przyjąć jako fałszywe, a aktywny acykliczny graf uporządkować topologicznie. Nie wykonujemy kontrapozycji przy prezentowaniu D; nie jest ona potrzebna do sprawdzania spójności tego języka.

## Algorytmy i minimalna zmiana

Każda zmiana Δ jest nowym wymaganym faktem na istniejącym węźle. Zawsze zaczynamy od spójnej bazy S₀. Trzy zmiany przypisane do scaffoldu są niezależnymi przypadkami, nie kolejnymi krokami jednej sekwencji.

### Dopisanie i wykrycie — `append_detect`

Buduje kandydata z A₀ ∪ {Δ}, propaguje i zgłasza konflikty. Nie wycofuje starych hipotez, więc R pozostaje identyczne. Przy zgodnej zmianie zatwierdza kandydata. Przy konflikcie zapisuje go jako pending i zachowuje osobno niezmienioną zatwierdzoną bazę. Rozróżnia konflikt z hipotezą od konfliktu samych wymagań, ale żadnego nie naprawia.

### Minimalne wycofanie — `minimal_repair`

Nie wolno usuwać wymagań ani nowej informacji. Dozwolone jest wyłącznie wycofanie starych założeń inferred i przeliczenie ich skutków.

\[
X^*\in\arg\min_{X\subseteq A_{\mathrm{inferred}}}|X|,
\quad \Gamma((A_0\cup\{\Delta\})\setminus X)=\mathrm{spójny}.
\]

```text
kandydat := A₀ ∪ {Δ}
jeśli kandydat jest spójny: zatwierdź bez wycofań
jeśli wymagania z kandydata są niespójne:
    zgłoś konflikt wymagań; zachowaj zatwierdzoną bazę
w przeciwnym razie:
    dla k = 1, ..., liczba starych hipotez:
        sprawdź każdy k-elementowy zbiór X hipotez
        zbierz wszystkie X, dla których kandydat bez X jest spójny
        jeśli znaleziono rozwiązania:
            zapisz wszystkie optima
            wybierz pierwsze według posortowanych ID
            zatwierdź kandydata bez X, przelicz R i D; zakończ
```

Ograniczamy scaffold do ośmiu hipotez, czyli najwyżej 256 podzbiorów. Pierwszy poziom z rozwiązaniem dowodzi minimalnej liczebności. Algorytm nie korzysta z gold.json do szukania naprawy ani do rozstrzygania remisów. Wycofania pośrednich i końcowych wniosków nie są dodatkowo liczone jako koszt A; raportujemy je osobno jako zmiany R i D.

## Dane i wzorce

Jeden system zamówień ma 18 stanów, 15 akcji i 60 przejść. Uwzględnia próby płatności, brak zapasów, przepakowanie, ponowną dostawę, anulowanie, zwroty, wcześniejszą refundację i wymianę towaru. Jest deterministyczny, ma osiągalne wszystkie stany i pojedynczy warunek na przejście. Jego macierz stan–akcja pokazuje rzeczywiste wykorzystanie wspólnej przestrzeni 270 par.

Lokalne scaffoldy używają tego samego słownika, lecz dotyczą oddzielnych scenariuszy polityk. Nie łączymy ich hipotez w jeden globalny zbiór i nie utrzymujemy, że każde lokalne założenie wynika z bazowej maszyny.

| Scaffold | Motyw | Minimum dla konfliktu z hipotezą | Liczba optimów |
|---|---|---:|---:|
| S01 | płatność przed wysyłką | 1 | 1 |
| S02 | łańcuch autoryzacji i ryzyka | 1 | 2 |
| S03 | wykluczenie dostępności i braku zapasów | 1 | 1 |
| S04 | przechodnia zależność uzupełnienia zapasów | 1 | 1 |
| S05 | aktywowany cykl przygotowania i pakowania | 1 | 1 |
| S06 | aktywowany przechodni cykl dostawy | 1 | 1 |
| S07 | dwa niezależne konflikty anulowania | 2 | 1 |
| S08 | dwie niezależne ścieżki uzasadnienia zwrotu | 2 | 4 |
| S09 | wspólna hipoteza źródłowa dwóch konfliktów | 1 | 1 |
| S10 | remis napraw przy niezależnym fakturowaniu | 1 | 2 |

Każda baza ma niezależny łańcuch audytu, którego fakt końcowy i implikacja przechodnia są chronionymi wnioskami. S10 zawiera również niezależny wniosek o archiwizacji faktury w przypadkach, w których zmiana nie dotyczy fakturowania. W każdym scaffoldzie zgodna zmiana dodaje nowe żądanie i wyprowadza z istniejącej relacji jego skutek (zlecenie obsługi), konflikt z hipotezą wymaga rewizji relacji, a konflikt samych wymagań wymaga eskalacji.

Cztery pliki danych to system.json, scaffolds.json, cases.json i gold.json. Gold zawiera ręcznie ustalone rdzenie, minima, wszystkie dopuszczalne optima i chronione wnioski. Specyfikacja autorska `scripts/build_revision_dataset.py` odtwarza te pliki z jawnych list; nie importuje silnika rewizji i nie oblicza wzorców badanym algorytmem. Testy niezależnie sprawdzają wzorce poprzez enumerację wartościowań boolowskich i sortowanie topologiczne.

## Metryki i interpretacja

- **Detekcja i klasyfikacja**: rozpoznanie konfliktu oraz jego rodzaju — zgodny, z hipotezą, z wymaganiem.
- **Lokalizacja**: zgodność całego zbioru minimalnych rdzeni z wzorcem.
- **Spójność kandydata przed/po i zatwierdzonego scaffoldu**: trzy osobne wartości. Zatwierdzony graf może być spójny tylko dlatego, że zmiana nie została przyjęta.
- **Przyjęcie zmiany i ochrona wymagań**: sprawdzamy oba warunki; usunięcie nowego faktu nie jest naprawą.
- **Zachowanie niezwiązanych wniosków**: odsetek wcześniej oznaczonych zapytań mających zachowane niezależne uzasadnienie i brak przeciwnego dowodu. To nie jest twierdzenie o zachowaniu całej wiedzy.
- **Koszt naprawy**: liczba wycofanych starych hipotez. Dla pending/konfliktu wymagań jest nieokreślony, nie zero. Luka względem minimum jest liczona tylko dla przyjętych zmian z istniejącą naprawą.
- **Zmiany struktury i wniosków**: osobno liczba wycofań A, różnica symetryczna relacji R i różnica symetryczna kluczy wniosków D. Zmiana samego uzasadnienia zachowanego wniosku nie jest jego utratą.

Pełny przebieg ma 60 ocen (30 przypadków × dwa algorytmy). To deterministyczne wykonania kodu na danych wzorcowych, nie mocki i nie wyniki LLM. Oczekujemy, że oba algorytmy wykryją konflikty, lecz tylko rewizja przyjmie zmiany kolidujące z hipotezami. Wymagań nie naprawiamy automatycznie. Pełne wyniki i diagramy generuje runner; nie deklarujemy sukcesu niezależnie od zgodności zapisanych wyników ze wzorcami.

Nie wykonujemy testów istotności ani sztucznych powtórzeń. Jeden system i 30 przygotowanych przykładów wystarczają do weryfikacji mechanizmu, ale nie do wniosku o skuteczności w innych domenach czy przewadze określonego LLM.

## Wyniki dostarczonego przebiegu

W `results/revision_01` wykonano wszystkie 60 ocen. Oba algorytmy uzyskały zgodną ze wzorcem detekcję, klasyfikację i pełną lokalizację rdzeni w 30/30 swoich przypadków.

| Rodzaj zmiany | Dopisanie i wykrycie | Minimalna rewizja |
|---|---|---|
| zgodna (10) | 10 przyjętych, spójnych | 10 przyjętych, bez wycofań |
| konflikt z hipotezą (10) | 10 sprzecznych kandydatów pending | 10 spójnych napraw i przyjętych zmian |
| konflikt wymagań (10) | 10 eskalacji, zatwierdzona baza bez zmian | 10 eskalacji, zatwierdzona baza bez zmian |

Naprawa wycofała po jednym założeniu w ośmiu przypadkach i po dwa w S07 oraz S08. Każdy koszt osiągnął minimum wzorcowe; zgadzały się również wszystkie alternatywne rozwiązania minimalne. S08 ma cztery optima, S02 i S10 po dwa. W obu wariantach zachowano 62/62 oznaczone niezwiązane wnioski; wszystkie zatwierdzone scaffoldy pozostały spójne. Wariant kontrolny przyjął jednak tylko 10 zmian, a rewizja 20 — spójność zatwierdzonego grafu sama nie pokazuje tej różnicy.

To wyniki wykonania algorytmów na kontrolowanych przykładach, nie dowód skuteczności LLM ani generalizacji na inne systemy. Pełne metryki, uzasadnienia i diagramy są w wygenerowanym raporcie i logu.

## Uruchomienie i odtwarzalność

```bash
source .venv/bin/activate
python -m src.revision validate data/orders_revision
python -m src.revision run --data data/orders_revision --out results/revision_01
python -m src.revision analyze results/revision_01
python -m pytest -q
```

Runner tworzy manifest, pełny snapshot danych i wzorców, revision.jsonl, cases.csv, report.md, macierz systemu, wykresy wyników i kosztu oraz dziesięć diagramów po trzy niezależne przypadki. Identyczne polecenie wznawia brakujące przypadki bez powtarzania ukończonych. Zmiana kodu, danych lub konfiguracji wymaga nowego katalogu wyników. Uszkodzony lub powtórzony rekord kończy się czytelnym błędem zamiast cichego mieszania wyników.

Analiza działa po przeniesieniu katalogu wyników, wyłącznie na snapshocie. Przelicza Γ i metryki ze zapisanych założeń. Niepełny log otrzymuje wyraźne oznaczenie i liczbę brakujących rekordów. Oryginalne eksperymenty LLM i historyczne wyniki pozostają zachowane; ich wznowienie po zmianie kodu nadal podlega dotychczasowej kontroli fingerprintu.
