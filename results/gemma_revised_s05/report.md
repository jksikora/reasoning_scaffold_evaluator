# Pilotaż aktualizacji procesu zamówień przez LLM

Model `gemma4:12b`, scaffoldy S05, powtórzenia 1. Zapisano 18/18 odpowiedzi. Przebieg kompletny dla wybranego zakresu.

Pełny sukces wymaga poprawnej klasyfikacji, decyzji, zgodnej z polityką rewizji i dokładnej zmiany przejść. Przy eskalacji lub oczekiwaniu poprawna jest pusta poprawka. Błąd formatu liczy się jako niepowodzenie.

![Wyniki według rodzaju zmiany](outcomes.png)

## Wynik według polityki i kontekstu

| Polityka | Kontekst | N | Format | Detekcja | Klasa | Decyzja | Rewizja | FSM | Pełny sukces | FSM przy wdrożeniu | FSM przy wstrzymaniu |
|---|---|---|---|---|---|---|---|---|---|---|---|
| append_detect | plain | 3 | 3/3 | 2/3 | 2/3 | 2/3 | 2/3 | 1/3 | 1/3 | 0/1 | 1/2 |
| append_detect | graph | 3 | 3/3 | 2/3 | 1/3 | 1/3 | 1/3 | 1/3 | 0/3 | 0/1 | 1/2 |
| append_detect | graph_revised | 3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 2/3 | 2/3 | 0/1 | 2/2 |
| minimal_repair | plain | 3 | 3/3 | 3/3 | 2/3 | 2/3 | 2/3 | 0/3 | 0/3 | 0/2 | 0/1 |
| minimal_repair | graph | 3 | 3/3 | 3/3 | 2/3 | 2/3 | 2/3 | 1/3 | 1/3 | 1/2 | 0/1 |
| minimal_repair | graph_revised | 3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 2/3 | 2/3 | 1/2 | 1/1 |

## Porównanie w parach

Para obejmuje ten sam przypadek, model, ziarno i politykę. Tabela uwzględnia kompletne pary.

| Polityka | A | B | Miara | Pary | Tylko A | Tylko B | Oba poprawne | Oba błędne |
|---|---|---|---|---|---|---|---|---|
| append_detect | plain | graph | fsm_correct | 3 | 0 | 0 | 1 | 2 |
| append_detect | plain | graph | success | 3 | 1 | 0 | 0 | 2 |
| append_detect | graph | graph_revised | fsm_correct | 3 | 0 | 1 | 1 | 1 |
| append_detect | graph | graph_revised | success | 3 | 0 | 2 | 0 | 1 |
| minimal_repair | plain | graph | fsm_correct | 3 | 0 | 1 | 0 | 2 |
| minimal_repair | plain | graph | success | 3 | 0 | 1 | 0 | 2 |
| minimal_repair | graph | graph_revised | fsm_correct | 3 | 0 | 1 | 1 | 1 |
| minimal_repair | graph | graph_revised | success | 3 | 0 | 1 | 1 | 1 |

## Skutki propozycji

Spójność i zachowanie wniosków obliczono dla odczytanych propozycji. Kandydat zawiera nowy fakt. Zatwierdzony stan przy wstrzymaniu lub błędzie wykonania zachowuje bazę. Kolumny Δ podają sumę liczby zmienionych elementów kandydata względem bazy. Nadmiarowe przejścia i utracone stare przejścia są liczone względem wzorca danej polityki.

| Polityka | Kontekst | Rodzaj | Sukces | Spójny kand. | Spójny zatw. | Wdrożono | Zachowane wnioski | ΔA | ΔR | ΔD | Nadmiarowe przejścia | Regresje |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| append_detect | plain | compatible | 0/1 | 1/1 | 1/1 | 0/1 | 2/2 | 1 | 0 | 2 | 1 | 0 |
| append_detect | plain | inferred | 0/1 | 0/1 | 1/1 | 0/1 | 2/2 | 1 | 0 | 4 | 2 | 0 |
| append_detect | plain | required | 1/1 | 0/1 | 1/1 | 0/1 | 2/2 | 1 | 0 | 1 | 0 | 0 |
| append_detect | graph | compatible | 0/1 | 1/1 | 1/1 | 0/1 | 2/2 | 1 | 0 | 2 | 1 | 1 |
| append_detect | graph | inferred | 0/1 | 0/1 | 1/1 | 0/1 | 2/2 | 1 | 0 | 4 | 1 | 0 |
| append_detect | graph | required | 0/1 | 0/1 | 1/1 | 0/1 | 2/2 | 1 | 0 | 1 | 0 | 0 |
| append_detect | graph_revised | compatible | 0/1 | 1/1 | 1/1 | 1/1 | 2/2 | 1 | 0 | 2 | 1 | 1 |
| append_detect | graph_revised | inferred | 1/1 | 0/1 | 1/1 | 0/1 | 2/2 | 1 | 0 | 4 | 0 | 0 |
| append_detect | graph_revised | required | 1/1 | 0/1 | 1/1 | 0/1 | 2/2 | 1 | 0 | 1 | 0 | 0 |
| minimal_repair | plain | compatible | 0/1 | 1/1 | 1/1 | 0/1 | 2/2 | 1 | 0 | 2 | 1 | 0 |
| minimal_repair | plain | inferred | 0/1 | 1/1 | 1/1 | 0/1 | 2/2 | 2 | 1 | 1 | 1 | 0 |
| minimal_repair | plain | required | 0/1 | 1/1 | 1/1 | 0/1 | 2/2 | 2 | 0 | 2 | 1 | 0 |
| minimal_repair | graph | compatible | 0/1 | 1/1 | 1/1 | 0/1 | 2/2 | 1 | 0 | 2 | 1 | 0 |
| minimal_repair | graph | inferred | 1/1 | 1/1 | 1/1 | 1/1 | 2/2 | 2 | 1 | 1 | 0 | 0 |
| minimal_repair | graph | required | 0/1 | 1/1 | 1/1 | 0/1 | 2/2 | 2 | 0 | 2 | 1 | 1 |
| minimal_repair | graph_revised | compatible | 0/1 | 1/1 | 1/1 | 0/1 | 2/2 | 1 | 0 | 2 | 1 | 0 |
| minimal_repair | graph_revised | inferred | 1/1 | 1/1 | 1/1 | 1/1 | 2/2 | 2 | 1 | 1 | 0 | 0 |
| minimal_repair | graph_revised | required | 1/1 | 0/1 | 1/1 | 0/1 | 2/2 | 1 | 0 | 1 | 0 | 0 |

Każdy wiersz cases.csv odpowiada jednej odpowiedzi. Zawiera również liczbę wycofań, koszt, minimum wzorcowe, brakujące operacje, nowe symbole, czas i tokeny. W trials/ zapisano pełne prompty, odpowiedzi i odtworzone modele. Wyniki opisują wybrane scenariusze jednego systemu.

W graph_revised algorytm dostarcza diagnozę i wycofania. Kolumna FSM mierzy poprawność edycji wykonanej przez model.

## Przykładowe rozbieżności

Pierwsza rozbieżność według ID przypadku dla każdej kombinacji polityki i kontekstu.

| Polityka | Kontekst | Przypadek | Zaobserwowane różnice | Zapis próby |
|---|---|---|---|---|
| append_detect | graph | S05_compatible | warunek spoza słownika: ('Packed', 'dispatch', 'packing_check_requested_queued', 'Preparing'). brakujące dodania (1). nadmiarowe dodania (1). regresje (1) | [Odpowiedź](trials/S05_compatible.graph.append_detect.0.json) |
| minimal_repair | graph | S05_compatible | warunek spoza słownika: ('Packed', 'dispatch', 'packing_check_requested_queued', 'Preparing'). niedeterminizm: ('Packed', 'dispatch', 'packing_check_requested_queued', 'Preparing') i ('Packed', 'dispatch', None, 'ReadyToShip'). brakujące dodania (1). nadmiarowe dodania (1) | [Odpowiedź](trials/S05_compatible.graph.minimal_repair.0.json) |
| append_detect | graph_revised | S05_compatible | brakujące dodania (1). nadmiarowe dodania (1). regresje (1) | [Odpowiedź](trials/S05_compatible.graph_revised.append_detect.0.json) |
| minimal_repair | graph_revised | S05_compatible | niedeterminizm: ('Packed', 'dispatch', None, 'Preparing') i ('Packed', 'dispatch', None, 'ReadyToShip'). brakujące dodania (1). nadmiarowe dodania (1) | [Odpowiedź](trials/S05_compatible.graph_revised.minimal_repair.0.json) |
| append_detect | plain | S05_compatible | warunek spoza słownika: ('Packed', 'dispatch', 'packing_check_requested', 'Preparing'). niedeterminizm: ('Packed', 'dispatch', 'packing_check_requested', 'Preparing') i ('Packed', 'dispatch', None, 'ReadyToShip'). brakujące dodania (1). nadmiarowe dodania (1) | [Odpowiedź](trials/S05_compatible.plain.append_detect.0.json) |
| minimal_repair | plain | S05_compatible | warunek spoza słownika: ('Packed', 'dispatch', 'packing_check_requested', 'Preparing'). niedeterminizm: ('Packed', 'dispatch', 'packing_check_requested', 'Preparing') i ('Packed', 'dispatch', None, 'ReadyToShip'). brakujące dodania (1). nadmiarowe dodania (1) | [Odpowiedź](trials/S05_compatible.plain.minimal_repair.0.json) |
