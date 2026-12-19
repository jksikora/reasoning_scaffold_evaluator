# Pilotaż aktualizacji procesu zamówień przez LLM

Model `gemma4:12b`, scaffoldy S01, S02, S03, S04, S05, S06, S07, S08, S09, S10, powtórzenia 1. Zapisano 60/60 odpowiedzi. Przebieg kompletny dla wybranego zakresu.

Pełny sukces wymaga poprawnej klasyfikacji, decyzji, zgodnej z polityką rewizji i dokładnej zmiany przejść. Przy eskalacji lub oczekiwaniu poprawna jest pusta poprawka. Błąd formatu liczy się jako niepowodzenie.

![Wyniki według rodzaju zmiany](outcomes.png)

## Wynik według polityki i kontekstu

| Polityka | Kontekst | N | Format | Detekcja | Klasa | Decyzja | Rewizja | FSM | Pełny sukces | FSM przy wdrożeniu | FSM przy wstrzymaniu |
|---|---|---|---|---|---|---|---|---|---|---|---|
| append_detect | graph_guided | 30 | 30/30 | 30/30 | 30/30 | 30/30 | 30/30 | 30/30 | 30/30 | 10/10 | 20/20 |
| minimal_repair | graph_guided | 30 | 30/30 | 30/30 | 30/30 | 30/30 | 30/30 | 30/30 | 30/30 | 20/20 | 10/10 |

## Porównanie w parach

Para obejmuje ten sam przypadek, model, ziarno i politykę. Tabela uwzględnia kompletne pary.

| Polityka | A | B | Miara | Pary | Tylko A | Tylko B | Oba poprawne | Oba błędne |
|---|---|---|---|---|---|---|---|---|

## Skutki propozycji

Spójność i zachowanie wniosków obliczono dla odczytanych propozycji. Kandydat zawiera nowy fakt. Zatwierdzony stan przy wstrzymaniu lub błędzie wykonania zachowuje bazę. Kolumny Δ podają sumę liczby zmienionych elementów kandydata względem bazy. Nadmiarowe przejścia i utracone stare przejścia są liczone względem wzorca danej polityki.

| Polityka | Kontekst | Rodzaj | Sukces | Spójny kand. | Spójny zatw. | Wdrożono | Zachowane wnioski | ΔA | ΔR | ΔD | Nadmiarowe przejścia | Regresje |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| append_detect | graph_guided | compatible | 10/10 | 10/10 | 10/10 | 10/10 | 21/21 | 10 | 0 | 20 | 0 | 0 |
| append_detect | graph_guided | inferred | 10/10 | 0/10 | 10/10 | 0/10 | 21/21 | 10 | 0 | 24 | 0 | 0 |
| append_detect | graph_guided | required | 10/10 | 0/10 | 10/10 | 0/10 | 20/20 | 10 | 0 | 10 | 0 | 0 |
| minimal_repair | graph_guided | compatible | 10/10 | 10/10 | 10/10 | 10/10 | 21/21 | 10 | 0 | 20 | 0 | 0 |
| minimal_repair | graph_guided | inferred | 10/10 | 10/10 | 10/10 | 10/10 | 21/21 | 22 | 12 | 52 | 0 | 0 |
| minimal_repair | graph_guided | required | 10/10 | 0/10 | 10/10 | 0/10 | 20/20 | 10 | 0 | 10 | 0 | 0 |

Każdy wiersz cases.csv odpowiada jednej odpowiedzi. Zawiera również liczbę wycofań, koszt, minimum wzorcowe, brakujące operacje, nowe symbole, czas i tokeny. W trials/ zapisano pełne prompty, odpowiedzi i odtworzone modele. Wyniki opisują wybrane scenariusze jednego systemu.

## Wpływ korekty

| Polityka | Pierwsza próba | Ostatnia próba | Korekty | Tokeny wej. | Tokeny wyj. | Sekundy |
|---|---|---|---|---|---|---|
| append_detect | 30/30 | 30/30 | 0 | 21326 | 884 | 285.560 |
| minimal_repair | 30/30 | 30/30 | 0 | 21922 | 1643 | 445.250 |

Raport przeliczono po zmianie następujących plików od czasu rozpoczęcia generacji: `src/web.py`.
