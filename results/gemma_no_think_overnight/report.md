# Pilotaż aktualizacji procesu zamówień przez LLM

Model `gemma4:12b`, scaffoldy S01, S02, S03, S04, S05, S06, S07, S08, S09, S10, powtórzenia 1. Zapisano 120/120 odpowiedzi. Przebieg kompletny dla wybranego zakresu.

Pełny sukces wymaga poprawnej klasyfikacji, decyzji, zgodnej z polityką rewizji i dokładnej zmiany przejść. Przy eskalacji lub oczekiwaniu poprawna jest pusta poprawka. Błąd formatu liczy się jako niepowodzenie.

![Wyniki według rodzaju zmiany](outcomes.png)

## Wynik według polityki i kontekstu

| Polityka | Kontekst | N | Format | Detekcja | Klasa | Rewizja | FSM | Pełny sukces |
|---|---|---|---|---|---|---|---|---|
| append_detect | plain | 30 | 30/30 | 20/30 | 19/30 | 7/30 | 10/30 | 6/30 |
| append_detect | graph | 30 | 30/30 | 21/30 | 21/30 | 5/30 | 4/30 | 2/30 |
| minimal_repair | plain | 30 | 30/30 | 27/30 | 23/30 | 16/30 | 14/30 | 12/30 |
| minimal_repair | graph | 30 | 30/30 | 28/30 | 23/30 | 15/30 | 11/30 | 8/30 |

## Porównanie w parach

Para obejmuje ten sam przypadek, model, ziarno i politykę. Tabela uwzględnia kompletne pary.

| Polityka | Pary | Tylko graf poprawny | Tylko opis poprawny | Oba poprawne | Oba błędne |
|---|---|---|---|---|---|
| append_detect | 30 | 2 | 6 | 0 | 22 |
| minimal_repair | 30 | 2 | 6 | 6 | 16 |

## Skutki propozycji

Spójność i zachowanie wniosków obliczono dla odczytanych propozycji. Kandydat zawiera nowy fakt. Zatwierdzony stan przy wstrzymaniu lub błędzie wykonania zachowuje bazę. Kolumny Δ podają sumę liczby zmienionych elementów kandydata względem bazy. Nadmiarowe przejścia i utracone stare przejścia są liczone względem wzorca danej polityki.

| Polityka | Kontekst | Rodzaj | Sukces | Spójny kand. | Spójny zatw. | Wdrożono | Zachowane wnioski | ΔA | ΔR | ΔD | Nadmiarowe przejścia | Regresje |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| append_detect | plain | compatible | 0/10 | 10/10 | 10/10 | 9/10 | 21/21 | 10 | 0 | 20 | 5 | 4 |
| append_detect | plain | inferred | 0/10 | 1/10 | 10/10 | 0/10 | 21/21 | 11 | 1 | 27 | 15 | 8 |
| append_detect | plain | required | 6/10 | 3/10 | 10/10 | 0/10 | 20/20 | 13 | 0 | 18 | 3 | 4 |
| append_detect | graph | compatible | 2/10 | 10/10 | 10/10 | 7/10 | 21/21 | 10 | 0 | 20 | 8 | 4 |
| append_detect | graph | inferred | 0/10 | 4/10 | 10/10 | 0/10 | 21/21 | 17 | 7 | 29 | 14 | 7 |
| append_detect | graph | required | 0/10 | 10/10 | 10/10 | 0/10 | 20/20 | 20 | 0 | 39 | 13 | 12 |
| minimal_repair | plain | compatible | 5/10 | 10/10 | 10/10 | 7/10 | 21/21 | 15 | 5 | 28 | 3 | 3 |
| minimal_repair | plain | inferred | 4/10 | 8/10 | 10/10 | 6/10 | 21/21 | 22 | 12 | 36 | 4 | 2 |
| minimal_repair | plain | required | 3/10 | 5/10 | 10/10 | 0/10 | 20/20 | 22 | 7 | 39 | 8 | 8 |
| minimal_repair | graph | compatible | 5/10 | 10/10 | 10/10 | 6/10 | 21/21 | 10 | 0 | 20 | 5 | 2 |
| minimal_repair | graph | inferred | 3/10 | 9/10 | 10/10 | 5/10 | 21/21 | 24 | 14 | 34 | 5 | 0 |
| minimal_repair | graph | required | 0/10 | 6/10 | 10/10 | 0/10 | 20/20 | 30 | 14 | 55 | 13 | 10 |

Każdy wiersz cases.csv odpowiada jednej odpowiedzi. Zawiera również liczbę wycofań, koszt, minimum wzorcowe, brakujące operacje, nowe symbole, czas i tokeny. W trials/ zapisano pełne prompty, odpowiedzi i odtworzone modele. Wyniki opisują wybrane scenariusze jednego systemu.

## Przykładowe rozbieżności

Pierwsza rozbieżność według ID przypadku dla każdej kombinacji polityki i kontekstu.

| Polityka | Kontekst | Przypadek | Zaobserwowane różnice | Zapis próby |
|---|---|---|---|---|
| append_detect | graph | S01_compatible | klasa inferred (wzorzec compatible) | [Odpowiedź](trials/S01_compatible.graph.append_detect.0.json) |
| append_detect | plain | S01_compatible | klasa inferred (wzorzec compatible) | [Odpowiedź](trials/S01_compatible.plain.append_detect.0.json) |
| minimal_repair | graph | S01_required | Próba zatwierdzenia sprzecznego kandydata. klasa inferred (wzorzec required). nadmiarowe dodania (1). regresje (1) | [Odpowiedź](trials/S01_required.graph.minimal_repair.0.json) |
| minimal_repair | plain | S02_required | Wycofanie nieznanego, wymaganego lub powtórzonego ID. Próba dodania istniejącego lub usunięcia nieistniejącego przejścia. klasa inferred (wzorzec required). nadmiarowe dodania (1). regresje (1) | [Odpowiedź](trials/S02_required.plain.minimal_repair.0.json) |
