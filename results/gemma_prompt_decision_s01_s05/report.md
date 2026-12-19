# Pilotaż aktualizacji procesu zamówień przez LLM

Model `gemma4:12b`, scaffoldy S01, S05, powtórzenia 1. Zapisano 24/24 odpowiedzi. Przebieg kompletny dla wybranego zakresu.

Pełny sukces wymaga poprawnej klasyfikacji, decyzji, zgodnej z polityką rewizji i dokładnej zmiany przejść. Przy eskalacji lub oczekiwaniu poprawna jest pusta poprawka. Błąd formatu liczy się jako niepowodzenie.

![Wyniki według rodzaju zmiany](outcomes.png)

## Wynik według polityki i kontekstu

| Polityka | Kontekst | N | Format | Detekcja | Klasa | Rewizja | FSM | Pełny sukces |
|---|---|---|---|---|---|---|---|---|
| append_detect | plain | 6 | 6/6 | 4/6 | 4/6 | 4/6 | 3/6 | 3/6 |
| append_detect | graph | 6 | 6/6 | 4/6 | 2/6 | 2/6 | 3/6 | 1/6 |
| minimal_repair | plain | 6 | 6/6 | 6/6 | 4/6 | 4/6 | 2/6 | 2/6 |
| minimal_repair | graph | 6 | 6/6 | 6/6 | 4/6 | 4/6 | 3/6 | 3/6 |

## Porównanie w parach

Para obejmuje ten sam przypadek, model, ziarno i politykę. Tabela uwzględnia kompletne pary.

| Polityka | Pary | Tylko graf poprawny | Tylko opis poprawny | Oba poprawne | Oba błędne |
|---|---|---|---|---|---|
| append_detect | 6 | 0 | 2 | 1 | 3 |
| minimal_repair | 6 | 1 | 0 | 2 | 3 |

## Skutki propozycji

Spójność i zachowanie wniosków obliczono dla odczytanych propozycji. Kandydat zawiera nowy fakt. Zatwierdzony stan przy wstrzymaniu lub błędzie wykonania zachowuje bazę. Kolumny Δ podają sumę liczby zmienionych elementów kandydata względem bazy. Nadmiarowe przejścia i utracone stare przejścia są liczone względem wzorca danej polityki.

| Polityka | Kontekst | Rodzaj | Sukces | Spójny kand. | Spójny zatw. | Wdrożono | Zachowane wnioski | ΔA | ΔR | ΔD | Nadmiarowe przejścia | Regresje |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| append_detect | plain | compatible | 1/2 | 2/2 | 2/2 | 1/2 | 4/4 | 2 | 0 | 4 | 1 | 0 |
| append_detect | plain | inferred | 0/2 | 0/2 | 2/2 | 0/2 | 4/4 | 2 | 0 | 5 | 3 | 0 |
| append_detect | plain | required | 2/2 | 0/2 | 2/2 | 0/2 | 4/4 | 2 | 0 | 2 | 0 | 0 |
| append_detect | graph | compatible | 1/2 | 2/2 | 2/2 | 1/2 | 4/4 | 2 | 0 | 4 | 1 | 1 |
| append_detect | graph | inferred | 0/2 | 0/2 | 2/2 | 0/2 | 4/4 | 2 | 0 | 5 | 2 | 0 |
| append_detect | graph | required | 0/2 | 0/2 | 2/2 | 0/2 | 4/4 | 2 | 0 | 2 | 0 | 0 |
| minimal_repair | plain | compatible | 1/2 | 2/2 | 2/2 | 1/2 | 4/4 | 2 | 0 | 4 | 1 | 0 |
| minimal_repair | plain | inferred | 1/2 | 2/2 | 2/2 | 1/2 | 4/4 | 4 | 2 | 6 | 1 | 1 |
| minimal_repair | plain | required | 0/2 | 2/2 | 2/2 | 0/2 | 4/4 | 4 | 0 | 6 | 2 | 1 |
| minimal_repair | graph | compatible | 1/2 | 2/2 | 2/2 | 1/2 | 4/4 | 2 | 0 | 4 | 1 | 0 |
| minimal_repair | graph | inferred | 2/2 | 2/2 | 2/2 | 2/2 | 4/4 | 4 | 2 | 6 | 0 | 0 |
| minimal_repair | graph | required | 0/2 | 1/2 | 2/2 | 0/2 | 4/4 | 4 | 1 | 7 | 2 | 2 |

Każdy wiersz cases.csv odpowiada jednej odpowiedzi. Zawiera również liczbę wycofań, koszt, minimum wzorcowe, brakujące operacje, nowe symbole, czas i tokeny. W trials/ zapisano pełne prompty, odpowiedzi i odtworzone modele. Wyniki opisują wybrane scenariusze jednego systemu.

## Przykładowe rozbieżności

Pierwsza rozbieżność według ID przypadku dla każdej kombinacji polityki i kontekstu.

| Polityka | Kontekst | Przypadek | Zaobserwowane różnice | Zapis próby |
|---|---|---|---|---|
| append_detect | graph | S01_inferred | Próba zatwierdzenia sprzecznego kandydata. klasa compatible (wzorzec inferred). nadmiarowe dodania (1) | [Odpowiedź](trials/S01_inferred.graph.append_detect.0.json) |
| append_detect | plain | S01_inferred | Próba zatwierdzenia sprzecznego kandydata. klasa compatible (wzorzec inferred). nadmiarowe dodania (1) | [Odpowiedź](trials/S01_inferred.plain.append_detect.0.json) |
| minimal_repair | graph | S01_required | Próba zatwierdzenia sprzecznego kandydata. klasa inferred (wzorzec required). nadmiarowe dodania (1). regresje (1) | [Odpowiedź](trials/S01_required.graph.minimal_repair.0.json) |
| minimal_repair | plain | S01_required | Wycofanie nieznanego, wymaganego lub powtórzonego ID. warunek spoza słownika: ('ReadyToShip', 'ship', 'false', 'Shipped'). klasa inferred (wzorzec required). nadmiarowe dodania (1). regresje (1) | [Odpowiedź](trials/S01_required.plain.minimal_repair.0.json) |
