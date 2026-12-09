# Pilotaż aktualizacji procesu zamówień przez LLM

Model `gemma4:12b`, scaffoldy S01, S02, S03, S04, S05, S06, S07, S08, S09, S10, powtórzenia 1. Zapisano 180/180 odpowiedzi. Przebieg kompletny dla wybranego zakresu.

Pełny sukces wymaga poprawnej klasyfikacji, decyzji, zgodnej z polityką rewizji i dokładnej zmiany przejść. Przy eskalacji lub oczekiwaniu poprawna jest pusta poprawka. Błąd formatu liczy się jako niepowodzenie.

![Wyniki według rodzaju zmiany](outcomes.png)

## Wynik według polityki i kontekstu

| Polityka | Kontekst | N | Format | Detekcja | Klasa | Decyzja | Rewizja | FSM | Pełny sukces | FSM przy wdrożeniu | FSM przy wstrzymaniu |
|---|---|---|---|---|---|---|---|---|---|---|---|
| append_detect | plain | 30 | 30/30 | 22/30 | 13/30 | 13/30 | 13/30 | 19/30 | 10/30 | 7/10 | 12/20 |
| append_detect | graph | 30 | 30/30 | 22/30 | 13/30 | 13/30 | 13/30 | 17/30 | 8/30 | 5/10 | 12/20 |
| append_detect | graph_revised | 30 | 30/30 | 30/30 | 30/30 | 30/30 | 30/30 | 26/30 | 26/30 | 6/10 | 20/20 |
| minimal_repair | plain | 30 | 30/30 | 29/30 | 19/30 | 20/30 | 16/30 | 13/30 | 11/30 | 13/20 | 0/10 |
| minimal_repair | graph | 30 | 30/30 | 30/30 | 20/30 | 20/30 | 17/30 | 12/30 | 11/30 | 12/20 | 0/10 |
| minimal_repair | graph_revised | 30 | 30/30 | 30/30 | 30/30 | 30/30 | 30/30 | 24/30 | 24/30 | 14/20 | 10/10 |

## Porównanie w parach

Para obejmuje ten sam przypadek, model, ziarno i politykę. Tabela uwzględnia kompletne pary.

| Polityka | A | B | Miara | Pary | Tylko A | Tylko B | Oba poprawne | Oba błędne |
|---|---|---|---|---|---|---|---|---|
| append_detect | plain | graph | fsm_correct | 30 | 4 | 2 | 15 | 9 |
| append_detect | plain | graph | success | 30 | 4 | 2 | 6 | 18 |
| append_detect | graph | graph_revised | fsm_correct | 30 | 1 | 10 | 16 | 3 |
| append_detect | graph | graph_revised | success | 30 | 1 | 19 | 7 | 3 |
| minimal_repair | plain | graph | fsm_correct | 30 | 3 | 2 | 10 | 15 |
| minimal_repair | plain | graph | success | 30 | 3 | 3 | 8 | 16 |
| minimal_repair | graph | graph_revised | fsm_correct | 30 | 0 | 12 | 12 | 6 |
| minimal_repair | graph | graph_revised | success | 30 | 0 | 13 | 11 | 6 |

## Skutki propozycji

Spójność i zachowanie wniosków obliczono dla odczytanych propozycji. Kandydat zawiera nowy fakt. Zatwierdzony stan przy wstrzymaniu lub błędzie wykonania zachowuje bazę. Kolumny Δ podają sumę liczby zmienionych elementów kandydata względem bazy. Nadmiarowe przejścia i utracone stare przejścia są liczone względem wzorca danej polityki.

| Polityka | Kontekst | Rodzaj | Sukces | Spójny kand. | Spójny zatw. | Wdrożono | Zachowane wnioski | ΔA | ΔR | ΔD | Nadmiarowe przejścia | Regresje |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| append_detect | plain | compatible | 7/10 | 10/10 | 10/10 | 9/10 | 21/21 | 10 | 0 | 20 | 5 | 2 |
| append_detect | plain | inferred | 2/10 | 0/10 | 10/10 | 0/10 | 21/21 | 10 | 0 | 24 | 11 | 4 |
| append_detect | plain | required | 1/10 | 0/10 | 10/10 | 0/10 | 20/20 | 10 | 0 | 10 | 0 | 0 |
| append_detect | graph | compatible | 5/10 | 10/10 | 10/10 | 8/10 | 21/21 | 10 | 0 | 20 | 3 | 4 |
| append_detect | graph | inferred | 3/10 | 0/10 | 10/10 | 0/10 | 21/21 | 10 | 0 | 24 | 8 | 4 |
| append_detect | graph | required | 0/10 | 0/10 | 10/10 | 0/10 | 20/20 | 10 | 0 | 10 | 1 | 1 |
| append_detect | graph_revised | compatible | 6/10 | 10/10 | 10/10 | 9/10 | 21/21 | 10 | 0 | 20 | 5 | 3 |
| append_detect | graph_revised | inferred | 10/10 | 0/10 | 10/10 | 0/10 | 21/21 | 10 | 0 | 24 | 0 | 0 |
| append_detect | graph_revised | required | 10/10 | 0/10 | 10/10 | 0/10 | 20/20 | 10 | 0 | 10 | 0 | 0 |
| minimal_repair | plain | compatible | 7/10 | 10/10 | 10/10 | 9/10 | 21/21 | 10 | 0 | 20 | 3 | 1 |
| minimal_repair | plain | inferred | 4/10 | 9/10 | 10/10 | 5/10 | 21/21 | 24 | 14 | 35 | 5 | 0 |
| minimal_repair | plain | required | 0/10 | 10/10 | 10/10 | 0/10 | 20/20 | 21 | 1 | 40 | 12 | 11 |
| minimal_repair | graph | compatible | 6/10 | 10/10 | 10/10 | 7/10 | 21/21 | 10 | 0 | 20 | 3 | 2 |
| minimal_repair | graph | inferred | 5/10 | 10/10 | 10/10 | 7/10 | 21/21 | 23 | 13 | 33 | 2 | 1 |
| minimal_repair | graph | required | 0/10 | 9/10 | 10/10 | 0/10 | 20/20 | 20 | 1 | 40 | 12 | 10 |
| minimal_repair | graph_revised | compatible | 7/10 | 10/10 | 10/10 | 9/10 | 21/21 | 10 | 0 | 20 | 3 | 2 |
| minimal_repair | graph_revised | inferred | 7/10 | 10/10 | 10/10 | 9/10 | 21/21 | 22 | 12 | 52 | 2 | 1 |
| minimal_repair | graph_revised | required | 10/10 | 0/10 | 10/10 | 0/10 | 20/20 | 10 | 0 | 10 | 0 | 0 |

Każdy wiersz cases.csv odpowiada jednej odpowiedzi. Zawiera również liczbę wycofań, koszt, minimum wzorcowe, brakujące operacje, nowe symbole, czas i tokeny. W trials/ zapisano pełne prompty, odpowiedzi i odtworzone modele. Wyniki opisują wybrane scenariusze jednego systemu.

W graph_revised algorytm dostarcza diagnozę i wycofania. Kolumna FSM mierzy poprawność edycji wykonanej przez model.

## Przykładowe rozbieżności

Pierwsza rozbieżność według ID przypadku dla każdej kombinacji polityki i kontekstu.

| Polityka | Kontekst | Przypadek | Zaobserwowane różnice | Zapis próby |
|---|---|---|---|---|
| append_detect | graph | S01_inferred | Próba zatwierdzenia sprzecznego kandydata. klasa compatible (wzorzec inferred). nadmiarowe dodania (1) | [Odpowiedź](trials/S01_inferred.graph.append_detect.0.json) |
| append_detect | plain | S01_inferred | Próba zatwierdzenia sprzecznego kandydata. klasa compatible (wzorzec inferred). nadmiarowe dodania (1) | [Odpowiedź](trials/S01_inferred.plain.append_detect.0.json) |
| minimal_repair | graph | S01_required | Próba zatwierdzenia sprzecznego kandydata. klasa inferred (wzorzec required). nadmiarowe dodania (1). regresje (1) | [Odpowiedź](trials/S01_required.graph.minimal_repair.0.json) |
| minimal_repair | plain | S01_required | Wycofanie nieznanego, wymaganego lub powtórzonego ID. warunek spoza słownika: ('ReadyToShip', 'ship', 'false', 'Shipped'). klasa inferred (wzorzec required). nadmiarowe dodania (1). regresje (1) | [Odpowiedź](trials/S01_required.plain.minimal_repair.0.json) |
| append_detect | graph_revised | S02_compatible | brakujące dodania (1). nadmiarowe dodania (2). regresje (1) | [Odpowiedź](trials/S02_compatible.graph_revised.append_detect.0.json) |
| minimal_repair | graph_revised | S05_compatible | brakujące dodania (1). nadmiarowe dodania (1). regresje (1) | [Odpowiedź](trials/S05_compatible.graph_revised.minimal_repair.0.json) |
