# Rewizja scaffoldów — revision_01

**Rzeczywiste wykonanie dwóch deterministycznych algorytmów. Bez LLM, bez odpowiedzi symulowanych.**

Status: **KOMPLETNY**; wyniki: 60/60; brakujące: 0.

Jeden system zamówień: 18 stanów, 15 akcji, 60 przejść; 55 wykorzystanych par (stan, akcja) z 270 możliwych. Dziesięć lokalnych scaffoldów, po trzy niezależne zmiany. To 30 przykładów jednego systemu, nie 10 niezależnych systemów.

Każdy przypadek zaczyna się od własnej niezmienionej bazy. Zmiany są gotowymi wymaganymi faktami. Nie oceniamy odczytu języka naturalnego ani generowania maszyny stanów.

## Wyniki według rodzaju zmiany

Udziały liczone na dostępnych rekordach; n jest podane osobno. Spójność kandydata i zatwierdzonego grafu są rozdzielone, żeby rollback nie ukrywał nieprzyjęcia zmiany.

| zmiana | algorytm | n | detekcja | klasyfikacja | rdzenie | kandydat spójny | zatwierdzony spójny | zmiana przyjęta | niezwiązane wnioski |
|---|---|---|---|---|---|---|---|---|---|
| Zmiana zgodna | Dopisanie i wykrycie | 10 | 1 | 1 | 1 | 1 | 1 | 1 | 1.000 |
| Zmiana zgodna | Minimalna rewizja | 10 | 1 | 1 | 1 | 1 | 1 | 1 | 1.000 |
| Konflikt z hipotezą | Dopisanie i wykrycie | 10 | 1 | 1 | 1 | 0 | 1 | 0 | 1.000 |
| Konflikt z hipotezą | Minimalna rewizja | 10 | 1 | 1 | 1 | 1 | 1 | 1 | 1.000 |
| Konflikt wymagań | Dopisanie i wykrycie | 10 | 1 | 1 | 1 | 0 | 1 | 0 | 1.000 |
| Konflikt wymagań | Minimalna rewizja | 10 | 1 | 1 | 1 | 0 | 1 | 0 | 1.000 |

![Wyniki algorytmów](plot_outcomes.png)

## Minimalność i ochrona wymagań

Minimum to liczba wycofanych starych założeń inferred. Dopisanie nowego faktu nie jest kosztem naprawy. Wymagania i nowy fakt są chronione. Sprawdzamy wszystkie podzbiory według rosnącej liczebności i zapisujemy wszystkie optima; wybieramy pierwsze według ID. Nowy fakt sprzeczny z wymaganiami pozostaje pending, a zatwierdzona baza nie jest modyfikowana.

Wariant kontrolny nie naprawia: przy konflikcie koszt naprawy i luka do minimum mają wartość pustą, nie zero. Wycofania A, zmiany relacji R i zmiany wniosków D to różne wielkości; szczegóły są w cases.csv.

| algorytm | wymagania zachowane | wynik zgodny ze wzorcem | pełny zbiór optimów zgodny |
|---|---|---|---|
| Dopisanie i wykrycie | 1 | 0.667 | nie szuka napraw |
| Minimalna rewizja | 1 | 1 | 1 |

![Minimalność napraw](plot_repair_cost.png)

## Wszystkie przypadki

| przypadek | kontrolny | rewizja | minimum | wycofano | optima | luka | zachowane wnioski |
|---|---|---|---|---|---|---|---|
| S01_compatible | PRZYJĘTA | PRZYJĘTA | 0 | – | 1 | 0 | 1.000 |
| S01_inferred | KONFLIKT — OCZEKUJE | NAPRAWIONA | 1 | A2 | 1 | 0 | 1.000 |
| S01_required | KONFLIKT WYMAGAŃ | KONFLIKT WYMAGAŃ | – | – | – | – | 1.000 |
| S02_compatible | PRZYJĘTA | PRZYJĘTA | 0 | – | 1 | 0 | 1.000 |
| S02_inferred | KONFLIKT — OCZEKUJE | NAPRAWIONA | 1 | A2 | 2 | 0 | 1.000 |
| S02_required | KONFLIKT WYMAGAŃ | KONFLIKT WYMAGAŃ | – | – | – | – | 1.000 |
| S03_compatible | PRZYJĘTA | PRZYJĘTA | 0 | – | 1 | 0 | 1.000 |
| S03_inferred | KONFLIKT — OCZEKUJE | NAPRAWIONA | 1 | A2 | 1 | 0 | 1.000 |
| S03_required | KONFLIKT WYMAGAŃ | KONFLIKT WYMAGAŃ | – | – | – | – | 1.000 |
| S04_compatible | PRZYJĘTA | PRZYJĘTA | 0 | – | 1 | 0 | 1.000 |
| S04_inferred | KONFLIKT — OCZEKUJE | NAPRAWIONA | 1 | A2 | 1 | 0 | 1.000 |
| S04_required | KONFLIKT WYMAGAŃ | KONFLIKT WYMAGAŃ | – | – | – | – | 1.000 |
| S05_compatible | PRZYJĘTA | PRZYJĘTA | 0 | – | 1 | 0 | 1.000 |
| S05_inferred | KONFLIKT — OCZEKUJE | NAPRAWIONA | 1 | A2 | 1 | 0 | 1.000 |
| S05_required | KONFLIKT WYMAGAŃ | KONFLIKT WYMAGAŃ | – | – | – | – | 1.000 |
| S06_compatible | PRZYJĘTA | PRZYJĘTA | 0 | – | 1 | 0 | 1.000 |
| S06_inferred | KONFLIKT — OCZEKUJE | NAPRAWIONA | 1 | A3 | 1 | 0 | 1.000 |
| S06_required | KONFLIKT WYMAGAŃ | KONFLIKT WYMAGAŃ | – | – | – | – | 1.000 |
| S07_compatible | PRZYJĘTA | PRZYJĘTA | 0 | – | 1 | 0 | 1.000 |
| S07_inferred | KONFLIKT — OCZEKUJE | NAPRAWIONA | 2 | A2, A3 | 1 | 0 | 1.000 |
| S07_required | KONFLIKT WYMAGAŃ | KONFLIKT WYMAGAŃ | – | – | – | – | 1.000 |
| S08_compatible | PRZYJĘTA | PRZYJĘTA | 0 | – | 1 | 0 | 1.000 |
| S08_inferred | KONFLIKT — OCZEKUJE | NAPRAWIONA | 2 | A2, A4 | 4 | 0 | 1.000 |
| S08_required | KONFLIKT WYMAGAŃ | KONFLIKT WYMAGAŃ | – | – | – | – | 1.000 |
| S09_compatible | PRZYJĘTA | PRZYJĘTA | 0 | – | 1 | 0 | 1.000 |
| S09_inferred | KONFLIKT — OCZEKUJE | NAPRAWIONA | 1 | A2 | 1 | 0 | 1.000 |
| S09_required | KONFLIKT WYMAGAŃ | KONFLIKT WYMAGAŃ | – | – | – | – | 1.000 |
| S10_compatible | PRZYJĘTA | PRZYJĘTA | 0 | – | 1 | 0 | 1.000 |
| S10_inferred | KONFLIKT — OCZEKUJE | NAPRAWIONA | 1 | A2 | 2 | 0 | 1.000 |
| S10_required | KONFLIKT WYMAGAŃ | KONFLIKT WYMAGAŃ | – | – | – | – | 1.000 |

## Wspólny system

![Połączenia stanów i akcji](plot_system.png)

## Diagramy przed, po dopisaniu i po rewizji

Relacje mają źródła w założeniach. Warunkowa relacja precedes jest aktywna dopiero po wyprowadzeniu jej warunku. Wniosek z przynajmniej jednym zachowanym uzasadnieniem pozostaje dostępny. W sprzecznym kandydacie pokazujemy wyniki propagacji z konfliktem, bez zasady eksplozji i bez nazywania ich klasycznymi konsekwencjami sprzecznej teorii.

### S01: Płatność przed wysyłką

![Płatność przed wysyłką](diagrams/S01.png)

### S02: Autoryzacja i kontrola ryzyka

![Autoryzacja i kontrola ryzyka](diagrams/S02.png)

### S03: Dostępność zapasów

![Dostępność zapasów](diagrams/S03.png)

### S04: Uzupełnienie zapasów

![Uzupełnienie zapasów](diagrams/S04.png)

### S05: Kolejność przygotowania i pakowania

![Kolejność przygotowania i pakowania](diagrams/S05.png)

### S06: Kolejność dostawy

![Kolejność dostawy](diagrams/S06.png)

### S07: Anulowanie: dwa równoczesne konflikty

![Anulowanie: dwa równoczesne konflikty](diagrams/S07.png)

### S08: Zwrot: alternatywne ścieżki uzasadnienia

![Zwrot: alternatywne ścieżki uzasadnienia](diagrams/S08.png)

### S09: Refundacja: wspólna przyczyna dwóch konfliktów

![Refundacja: wspólna przyczyna dwóch konfliktów](diagrams/S09.png)

### S10: Niezależna gałąź fakturowania

![Niezależna gałąź fakturowania](diagrams/S10.png)

## Interpretacja i ograniczenia

To kontrolowane przykłady z jawnie ustalonymi wzorcami, nie estymacja skuteczności na rzeczywistych zamówieniach. Niezwiązane wnioski mają niezależne uzasadnienia wskazane w danych. Ich zachowanie sprawdza poprawność rewizji, ale nie dowodzi zachowania dowolnej wiedzy w innych domenach. Nie wykonujemy testów istotności ani sztucznych powtórzeń.

Poprzedni pilot phi3:mini nie testował naprawy grafów: wszystkie kroki M1/M2 odrzucono przed generowaniem maszyny, a przypadki Z zatrzymały się na budowie scaffoldu. Tych wyników nie porównujemy liczbowo z niniejszym eksperymentem.

## Odtwarzalność

Fingerprint: `10d76156435e158364803a6779efbde927df3600f2ec6ecaaa2581dc6fdddd0f`. Dane i wzorce pochodzą ze snapshotu; wznowienie wymaga zgodności kodu, danych i konfiguracji. Analiza nie potrzebuje oryginalnego katalogu danych ani Ollamy.
