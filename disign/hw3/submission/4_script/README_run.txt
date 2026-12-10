ИНСТРУКЦИЯ ЗАПУСКА analyze.py

Требования: Python 3.9+, библиотеки matplotlib и numpy
    pip install matplotlib numpy

Расположение исходных файлов (UTF-8):
    hw3/analyze.py
    hw3/texts/my_1.txt
    hw3/texts/my_2.txt
    hw3/texts/ai_draft.txt
    hw3/texts/ai_final.txt   (появляется после редактирования)

Первый запуск (три текста, ai_final.txt ещё нет), из папки hw3:
    python3 analyze.py --out results_run1

Повторный запуск (четыре текста, те же настройки):
    python3 analyze.py --out results_run2

Другая папка с текстами:
    python3 analyze.py --dir /путь/к/текстам --out /путь/к/результатам

Скрипт только читает исходные файлы и не изменяет их.

Что создаётся в папке результатов:
    summary.csv           — все показатели, строка на текст
    comparison.csv        — таблица сравнения: показатели × тексты
    sentences_<текст>.csv — список предложений с длинами (для проверки разбиения)
    freq_<текст>.csv      — частотный список по убыванию частоты
    graphs.png            — графики Ципфа и Хипса на одинаковых начальных фрагментах
                            (длина = самый короткий текст, здесь 305 слов)

Выбранные для основного сравнения слова и знак заданы в начале analyze.py:
    TARGET_WORDS = ["что", "как"], TARGET_PUNCT_NAME = "dash"
