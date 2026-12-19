# Pilotaż aktualizacji procesu zamówień przez LLM

Model `gemma4:12b`, scaffoldy S01, S02, S03, S04, S05, S06, S07, S08, S09, S10, powtórzenia 1. Zapisano 21/60 odpowiedzi. Przebieg niepełny.

Pełny sukces wymaga poprawnej klasyfikacji, decyzji, zgodnej z polityką rewizji i dokładnej zmiany przejść. Przy eskalacji lub oczekiwaniu poprawna jest pusta poprawka. Błąd formatu liczy się jako niepowodzenie.

![Wyniki według rodzaju zmiany](outcomes.png)

## Wynik według polityki i kontekstu

| Polityka | Kontekst | N | Format | Detekcja | Klasa | Decyzja | Rewizja | FSM | Pełny sukces | FSM przy wdrożeniu | FSM przy wstrzymaniu |
|---|---|---|---|---|---|---|---|---|---|---|---|
| append_detect | graph_guided | 11 | 11/11 | 11/11 | 11/11 | 11/11 | 11/11 | 7/11 | 7/11 | 0/4 | 7/7 |
| minimal_repair | graph_guided | 10 | 10/10 | 10/10 | 10/10 | 10/10 | 9/10 | 3/10 | 3/10 | 0/7 | 3/3 |

## Porównanie w parach

Para obejmuje ten sam przypadek, model, ziarno i politykę. Tabela uwzględnia kompletne pary.

| Polityka | A | B | Miara | Pary | Tylko A | Tylko B | Oba poprawne | Oba błędne |
|---|---|---|---|---|---|---|---|---|

## Skutki propozycji

Spójność i zachowanie wniosków obliczono dla odczytanych propozycji. Kandydat zawiera nowy fakt. Zatwierdzony stan przy wstrzymaniu lub błędzie wykonania zachowuje bazę. Kolumny Δ podają sumę liczby zmienionych elementów kandydata względem bazy. Nadmiarowe przejścia i utracone stare przejścia są liczone względem wzorca danej polityki.

| Polityka | Kontekst | Rodzaj | Sukces | Spójny kand. | Spójny zatw. | Wdrożono | Zachowane wnioski | ΔA | ΔR | ΔD | Nadmiarowe przejścia | Regresje |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| append_detect | graph_guided | compatible | 0/4 | 4/4 | 4/4 | 0/4 | 8/8 | 4 | 0 | 8 | 0 | 0 |
| append_detect | graph_guided | inferred | 4/4 | 0/4 | 4/4 | 0/4 | 8/8 | 4 | 0 | 5 | 0 | 0 |
| append_detect | graph_guided | required | 3/3 | 0/3 | 3/3 | 0/3 | 6/6 | 3 | 0 | 3 | 0 | 0 |
| minimal_repair | graph_guided | compatible | 0/4 | 4/4 | 4/4 | 0/4 | 8/8 | 4 | 0 | 8 | 0 | 0 |
| minimal_repair | graph_guided | inferred | 0/3 | 3/3 | 3/3 | 0/3 | 6/6 | 7 | 3 | 16 | 0 | 0 |
| minimal_repair | graph_guided | required | 3/3 | 0/3 | 3/3 | 0/3 | 6/6 | 3 | 0 | 3 | 0 | 0 |

Każdy wiersz cases.csv odpowiada jednej odpowiedzi. Zawiera również liczbę wycofań, koszt, minimum wzorcowe, brakujące operacje, nowe symbole, czas i tokeny. W trials/ zapisano pełne prompty, odpowiedzi i odtworzone modele. Wyniki opisują wybrane scenariusze jednego systemu.

## Wpływ korekty

| Polityka | Pierwsza próba | Ostatnia próba | Korekty | Tokeny wej. | Tokeny wyj. | Sekundy |
|---|---|---|---|---|---|---|
| append_detect | 7/11 | 7/11 | 4 | 9852 | 297 | 91.830 |
| minimal_repair | 3/10 | 3/10 | 7 | 11433 | 403 | 83.390 |

## Przykładowe rozbieżności

Pierwsza rozbieżność według ID przypadku dla każdej kombinacji polityki i kontekstu.

| Polityka | Kontekst | Przypadek | Zaobserwowane różnice | Zapis próby |
|---|---|---|---|---|
| append_detect | graph_guided | S01_compatible | add: brak wymaganych przejść [["ReadyToShip","dispatch",null,"Shipped"]]. brakujące dodania (1) | [Odpowiedź](trials/S01_compatible.graph_guided.append_detect.0.json) |
| minimal_repair | graph_guided | S01_compatible | add: brak wymaganych przejść [["ReadyToShip","dispatch",null,"Shipped"]]. brakujące dodania (1) | [Odpowiedź](trials/S01_compatible.graph_guided.minimal_repair.0.json) |

Raport przeliczono po zmianie następujących plików od czasu rozpoczęcia generacji: `src/guided.py`, `src/web.py`.
