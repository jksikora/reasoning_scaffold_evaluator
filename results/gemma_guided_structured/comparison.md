# Porównanie graph_guided z poprzednim przebiegiem

Źródła: gemma_revised_full i gemma_guided_structured. Wspólne przypadki, polityki i ziarna.

| Wariant bazowy | Pary | Bazowy sukces | Guided sukces | Tylko guided | Tylko bazowy |
|---|---:|---:|---:|---:|---:|
| plain | 60 | 21 | 60 | 39 | 0 |
| graph | 60 | 19 | 60 | 41 | 0 |
| graph_revised | 60 | 50 | 60 | 10 | 0 |

| Oczekiwana decyzja | Sukces guided |
|---|---:|
| apply | 30/30 |
| pending | 10/10 |
| escalate | 20/20 |

Graph_guided otrzymuje formalne efekty aktywnej procedury oraz ograniczenie liczby operacji. Porównanie mierzy poprawność wykonania takiej procedury przez model. Wynik pierwszej próby i koszt korekt są dostępne w raporcie przebiegu.
