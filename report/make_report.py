"""Збирає звіт (PDF) і презентацію (PPTX) з результатів ноутбуків: report/*.json, report/*.csv, fig/*.png.
Запуск після виконання всіх ноутбуків:  python report/make_report.py
Тест на інших результатах:  RETAIL_OUT=шлях python report/make_report.py --test"""
import json, os, sys, html, datetime
from pathlib import Path
import pandas as pd

ROOT = Path(os.environ.get('RETAIL_OUT', Path(__file__).resolve().parent.parent))
REP, FIG = ROOT/'report', ROOT/'fig'
TEST = '--test' in sys.argv
J = lambda n: json.loads((REP/n).read_text()) if (REP/n).exists() else {}
S, A, M, T = J('stats.json'), J('analysis.json'), J('models.json'), J('times.json')
res = pd.read_csv(REP/'results.csv')
imp = pd.read_csv(REP/'importance.csv', index_col=0).iloc[:, 0]
best = M['best']; b = res.set_index('Модель').loc[best]
rule = res.set_index('Модель').loc['Правило: купував за останні 90 днів']
pct = lambda x: f'{x*100:.1f}%'.replace('.', ',')
num = lambda x: f'{x:,}'.replace(',', ' ')
dec = lambda x, n=3: f'{x:.{n}f}'.replace('.', ',')
FEAT = {'recency_days': 'днів від останньої покупки', 'tenure_days': 'днів від першої покупки', 'orders': 'кількість замовлень',
        'revenue': 'сума покупок', 'items': 'кількість одиниць товару', 'products': 'кількість різних товарів',
        'months_active': 'місяців з покупками', 'orders_90d': 'замовлень за останні 90 днів', 'revenue_90d': 'сума за останні 90 днів',
        'avg_order': 'середній чек', 'orders_per_month': 'замовлень на місяць', 'returns_share': 'частка повернень', 'is_uk': 'покупець з Великої Британії'}
top3 = [FEAT.get(k, k) for k in imp.head(3).index]
c = S['checks']
loop_all, gb_one = T.get('ознаки: цикл Python, оцінка на всіх'), T.get('ознаки: groupby (1 зріз)')
speedup = loop_all / gb_one if gb_one else None

def table(df):
    h = ''.join(f'<th>{html.escape(str(x))}</th>' for x in df.columns)
    r = ''.join('<tr>' + ''.join(f'<td>{html.escape(str(v)).replace(".", ",") if isinstance(v, float) else html.escape(str(v))}</td>' for v in row) + '</tr>' for row in df.values)
    return f'<table><tr>{h}</tr>{r}</table>'
def img(name, cap): return f'<figure><img src="{(FIG/name).as_uri()}"><figcaption>{cap}</figcaption></figure>' if (FIG/name).exists() else ''

times = pd.DataFrame([(k, dec(v, 3) if v < 10 else dec(v, 1)) for k, v in T.items()], columns=['Операція', 'Час, с'])
checks = pd.DataFrame([(k, num(v), pct(v/S['rows_raw'])) for k, v in c.items()], columns=['Перевірка', 'Рядків', 'Частка'])
stamp = '<p class="test">ТЕСТОВИЙ ПРОГІН НА СИНТЕТИЧНИХ ДАНИХ, ЦИФРИ НЕ СПРАВЖНІ</p>' if TEST else ''

body = f'''
<section class="title">
<p>Міністерство освіти і науки України<br>Кам’янець-Подільський національний університет імені Івана Огієнка</p>
<p class="big">ПРОЄКТ<br>з дисципліни «Аналіз великих наборів даних»</p>
<p class="topic">Чи повернеться покупець інтернет-магазину?<br>Прогноз повторної покупки за даними Online Retail II</p>
<p class="who">Виконав: студент групи КН1-М26<br>Данильчук Андрій</p>
<p>Кам’янець-Подільський, {datetime.date.today().year}</p>{stamp}
</section>

<h1>1. Вступ</h1>
<p>Інтернет-магазину вигідніше втримати покупця, ніж залучити нового. Якщо заздалегідь знати, хто з покупців, найімовірніше,
не повернеться, магазин може вчасно надіслати йому нагадування чи знижку. Мета проєкту — за історією покупок передбачити,
чи зробить покупець хоча б одну покупку протягом наступних 90 днів, і з’ясувати, які чинники на це впливають.</p>
<p>Завдання проєкту: завантажити й очистити великий набір транзакцій; дослідити, як і коли покупці купують повторно;
побудувати ознаки для кожного покупця; порівняти просте рішення з трьома моделями; перевірити найкращу модель на даних з періоду,
якого вона не бачила.</p>

<h1>2. Дані</h1>
<p>Набір <b>Online Retail II</b> з UCI Machine Learning Repository (ліцензія CC BY 4.0) містить усі транзакції британського
онлайн-магазину подарунків за період з {S['date_min']} по {S['date_max']}. Файл xlsx ({S.get('xlsx_mb') or '≈45'} МБ) має два аркуші;
разом це <b>{num(S['rows_raw'])}</b> рядків і {S['cols_raw']} стовпців: номер рахунку, код і опис товару, кількість, дата, ціна,
код покупця і країна. У пам’яті pandas сирі дані займають {dec(S['mem_raw_mb'], 1)} МБ.</p>
<p>Перевірка якості даних:</p>{table(checks)}
<p>Рядки без коду покупця не можна зв’язати з людиною, тому для цієї задачі вони непридатні. Службові коди (поштові витрати, ручні
корекції, банківські комісії) і нульові ціни не є продажами товарів. Скасовані рахунки (номер починається з «C») не викинуто,
а збережено окремою таблицею: з них рахується частка повернень кожного покупця.</p>
<p>Після очищення лишилося {num(S['rows_sales'])} рядків продажів ({pct(S['share_left'])} від початкових) і {num(S['rows_returns'])}
рядків повернень: {num(S['customers'])} покупців, {num(S['invoices'])} замовлень, {num(S['products'])} товарів, {S['countries']} країн.
Перетворення текстових стовпців у категорії, а чисел у int32 і float32 зменшило обсяг продажів у пам’яті з
{dec(S['mem_sales_before_mb'], 1)} до {dec(S['mem_sales_after_mb'], 1)} МБ. Очищені дані збережено у форматі Parquet ({dec(S['parquet_sales_mb'], 1)} МБ).</p>

<h1>3. Аналіз даних</h1>
<p>Загальна виручка за два роки — {dec(A['total_mln'], 2)} млн £. Найбільша виручка була в місяці {A['peak_month']}
({dec(A['peak_k'], 1)} тис. £); видно сезонність перед Різдвом.</p>{img('revenue_month.png', 'Рис. 1. Виручка за місяцями')}
<p>{pct(A['one_order_share'])} покупців зробили лише одне замовлення. {pct(A['uk_share_customers'])} покупців з Великої Британії.
20% найбільших покупців дають {pct(A['top20_revenue_share'])} виручки.</p>{img('orders_per_customer.png', 'Рис. 2. Кількість замовлень на покупця')}
<p>Медіанний інтервал між двома замовленнями одного покупця — {dec(A['median_gap_days'], 0)} днів, а {pct(A['gap_le_90_share'])}
повторних замовлень зроблено не пізніше ніж через 90 днів після попереднього. Тому горизонт прогнозу 90 днів обрано як природний.</p>
{img('gap_hist.png', 'Рис. 3. Інтервали між замовленнями')}

<h1>4. Інструменти і швидкодія</h1>
<p>Робота виконана в Python 3: pandas і NumPy для обробки, PyArrow для формату Parquet, matplotlib для графіків, scikit-learn для моделей,
Jupyter для ноутбуків. Код і ноутбуки зберігаються в репозиторії GitHub. Час кожної операції виміряно в ноутбуках:</p>{table(times)}
<p>Читання xlsx — найповільніший крок, тому дані одразу перезаписано в Parquet, з якого вони читаються в десятки разів швидше.
Ознаки рахуються векторно через groupby; той самий підрахунок циклом Python по покупцях зайняв би
≈{dec(loop_all, 1)} с замість {dec(gb_one, 3)} с{f', тобто приблизно в {speedup:.0f} разів довше' if speedup else ''}.</p>

<h1>5. Моделі</h1>
<p>Для кожного покупця на дату зрізу рахуються ознаки лише з його покупок до цієї дати: давність, стаж, кількість замовлень і товарів,
сума покупок, середній чек, кількість активних місяців, активність за останні 90 днів, частка повернень і країна (Велика Британія чи ні).
Відповідь — 1, якщо покупець зробив покупку протягом 90 днів після зрізу.</p>
<p>Навчальна вибірка — шість зрізів з 01.03.2010 по 01.06.2011 ({num(M['n_train'])} рядків «покупець × зріз», частка тих, хто повернувся,
{pct(M['pos_train'])}). Перевірка — зріз 01.09.2011 ({num(M['n_test'])} покупців, повернулися {pct(M['pos_test'])}), тобто нові дані,
яких модель не бачила.</p>
<p>Порівнюються: просте рішення (завжди найчастіший клас); правило «повернеться, якщо купував за останні 90 днів»; логістична регресія
(з логарифмом сум і стандартизацією); випадковий ліс; градієнтний бустинг. У трьох моделях враховано незбалансованість класів.
Метрики: ROC-AUC (головна), F1, точність і повнота класу «повернеться», accuracy.</p>

<h1>6. Результати</h1>{table(res)}{img('models_auc.png', 'Рис. 4. ROC-AUC моделей на зрізі 01.09.2011')}
<p>Найкраща модель — <b>{best}</b>: ROC-AUC {dec(b['ROC-AUC'])}, F1 {dec(b['F1'])}. Просте правило за давністю дає ROC-AUC
{dec(rule['ROC-AUC'])} і F1 {dec(rule['F1'])}; просте рішення «найчастіший клас» має accuracy {dec(res.iloc[0]['Accuracy'])},
але не знаходить жодного покупця, який повернеться (F1 = 0), тому accuracy тут не підходить як головна метрика.</p>
{img('importance.png', 'Рис. 5. Важливість ознак (перемішування на тестовому зрізі)')}
<p>Найбільше на прогноз впливають: {', '.join(top3)}.</p>

<h1>7. Використання ШІ-асистента</h1>
<p>Під час роботи використовувався ШІ-асистент Claude (Anthropic). З його допомогою підготовлено каркас ноутбуків, код побудови
ознак і графіків, чернетку тексту звіту і презентації. Постановку задачі, вибір набору даних і горизонту прогнозу, запуск
ноутбуків на повних даних, перевірку результатів і пояснення коду виконав автор. Усі числа у звіті отримано з виконаних ноутбуків.</p>

<h1>8. Висновки</h1>
<p>Оброблено {num(S['rows_raw'])} транзакцій інтернет-магазину; після очищення для аналізу лишилося {num(S['customers'])} покупців.
Перехід на Parquet і векторні обчислення зробили повторні запуски швидкими. На нових даних (вересень–листопад 2011) модель
«{best}» передбачає повернення покупця з ROC-AUC {dec(b['ROC-AUC'])}, що {'краще' if b['ROC-AUC'] > rule['ROC-AUC'] else 'не краще'}
за просте правило за давністю ({dec(rule['ROC-AUC'])}). Найважливіші чинники — {', '.join(top3)}. Магазин може застосувати
модель, щоб щомісяця вибирати покупців з найменшою ймовірністю повернення і пропонувати їм знижку.</p>
<p>Обмеження: дані одного магазину і двох років; немає даних про відвідування сайту і розсилки; майже 1/4 рядків без коду покупця.</p>

<h1>Список джерел</h1><ol>
<li>Chen D. Online Retail II [Dataset]. UCI Machine Learning Repository, 2012. DOI: 10.24432/C5CG6D.</li>
<li>Chen D., Sain S. L., Guo K. Data mining for the online retail industry: A case study of RFM model-based customer segmentation using data mining. Journal of Database Marketing &amp; Customer Strategy Management, 2012, 19(3), 197–208.</li>
<li>Документація pandas. https://pandas.pydata.org/docs/</li>
<li>Документація scikit-learn. https://scikit-learn.org/stable/</li>
<li>Документація Apache Arrow / Parquet. https://arrow.apache.org/docs/python/</li>
</ol>'''

css = '''@page { size: A4; margin: 2cm 1.5cm 2cm 2.5cm; @bottom-center { content: counter(page); font-size: 10pt } }
body { font-family: "Times New Roman", "Liberation Serif", serif; font-size: 13pt; line-height: 1.35; text-align: justify }
h1 { font-size: 15pt; margin-top: 18pt; page-break-after: avoid } p { margin: 5pt 0; text-indent: 1cm }
.title { text-align: center; page-break-after: always; height: 24cm; display: flex; flex-direction: column; justify-content: space-between }
.title p { text-indent: 0; text-align: center } .big { font-size: 16pt; font-weight: bold } .topic { font-size: 18pt; font-weight: bold }
.who { text-align: right !important; margin-left: 9cm } .test { color: #c00; font-weight: bold }
table { border-collapse: collapse; width: 100%; font-size: 10.5pt; margin: 6pt 0; page-break-inside: avoid }
td, th { border: 1px solid #888; padding: 2pt 4pt } th { background: #eee }
figure { text-align: center; margin: 8pt 0; page-break-inside: avoid } img { max-width: 15cm; max-height: 9cm }
figcaption { font-size: 11pt } li { margin-bottom: 4pt }'''
from weasyprint import HTML
doc = f'<html><head><meta charset="utf-8"><style>{css}</style></head><body>{body}</body></html>'
(REP/'Zvit_Danylchuk.html').write_text(doc)
HTML(string=doc).write_pdf(REP/'Zvit_Danylchuk.pdf'); print('OK', REP/'Zvit_Danylchuk.pdf')

# ---------- презентація ----------
from pptx import Presentation
from pptx.util import Cm, Pt
from pptx.dml.color import RGBColor
p = Presentation(); p.slide_width, p.slide_height = Cm(33.867), Cm(19.05)
BLUE = RGBColor(0x1f, 0x3b, 0x73)
def slide(title, bullets=(), pic=None, tbl=None):
    s = p.slides.add_slide(p.slide_layouts[6])
    tb = s.shapes.add_textbox(Cm(1.5), Cm(0.8), Cm(31), Cm(2)).text_frame; tb.text = title
    tb.paragraphs[0].font.size = Pt(32); tb.paragraphs[0].font.bold = True; tb.paragraphs[0].font.color.rgb = BLUE
    w = Cm(14.5) if (pic or tbl is not None) else Cm(31)
    if bullets:
        tf = s.shapes.add_textbox(Cm(1.5), Cm(3.3), w, Cm(14)).text_frame; tf.word_wrap = True
        for i, t in enumerate(bullets):
            para = tf.paragraphs[0] if i == 0 else tf.add_paragraph(); para.text = '• ' + t; para.font.size = Pt(20); para.space_after = Pt(10)
    if pic and (FIG/pic).exists(): s.shapes.add_picture(str(FIG/pic), Cm(16.8), Cm(3.3), width=Cm(16))
    if tbl is not None:
        sh = s.shapes.add_table(len(tbl)+1, len(tbl.columns), Cm(16.8 if bullets else 1.5), Cm(3.3), Cm(16 if bullets else 31), Cm(1)*(len(tbl)+1)).table
        for j, col in enumerate(tbl.columns): sh.cell(0, j).text = str(col)
        for i, row in enumerate(tbl.values):
            for j, v in enumerate(row): sh.cell(i+1, j).text = str(v).replace('.', ',') if isinstance(v, float) else str(v)
        for r in sh.rows:
            for cl in r.cells:
                for para in cl.text_frame.paragraphs: para.font.size = Pt(13)
    if TEST:
        t = s.shapes.add_textbox(Cm(1.5), Cm(17.6), Cm(31), Cm(1)).text_frame; t.text = 'ТЕСТОВІ ДАНІ'; t.paragraphs[0].font.color.rgb = RGBColor(0xc0, 0, 0)
    return s
s = slide('Чи повернеться покупець інтернет-магазину?', ['Прогноз повторної покупки за даними Online Retail II',
          'Проєкт з дисципліни «Аналіз великих наборів даних»', 'Данильчук Андрій, КН1-М26'])
slide('1. Задача', ['Передбачити, чи купить покупець щось протягом наступних 90 днів',
      'Навіщо: вчасно помітити тих, хто може піти, і запропонувати знижку',
      f'Медіана між замовленнями — {dec(A["median_gap_days"], 0)} днів; {pct(A["gap_le_90_share"])} повторних замовлень — до 90 днів'], pic='gap_hist.png')
slide('2. Дані', [f'UCI Online Retail II: {num(S["rows_raw"])} рядків, {S["cols_raw"]} стовпців', f'{S["date_min"]} — {S["date_max"]}, магазин подарунків, Велика Британія',
      f'Без коду покупця: {pct(c["без CustomerID"]/S["rows_raw"])} рядків', f'Після очищення: {num(S["customers"])} покупців, {num(S["invoices"])} замовлень',
      f'{pct(A["one_order_share"])} покупців купили лише раз'], pic='revenue_month.png')
slide('3. Обробка великих даних', [f'xlsx → Parquet: читання {dec(T["читання xlsx (2 аркуші)"], 1)} с проти {dec(T["читання сирих даних з Parquet"], 2)} с',
      f'Типи category / int32 / float32: {dec(S["mem_sales_before_mb"], 1)} → {dec(S["mem_sales_after_mb"], 1)} МБ',
      f'Ознаки через groupby: {dec(gb_one, 2)} с; циклом було б ≈{dec(loop_all, 0)} с',
      'Ознаки лише з минулого, відповідь — з наступних 90 днів'])
slide('4. Моделі', ['Просте рішення і правило «купував за 90 днів»', 'Логістична регресія, випадковий ліс, градієнтний бустинг',
      f'Навчання: 6 зрізів 2010–2011 ({num(M["n_train"])} рядків)', f'Перевірка на нових даних: зріз 01.09.2011 ({num(M["n_test"])} покупців)'])
slide('5. Результати', [f'Найкраща: {best}', f'ROC-AUC {dec(b["ROC-AUC"])}, F1 {dec(b["F1"])}', f'Правило за давністю: ROC-AUC {dec(rule["ROC-AUC"])}',
      'Головні чинники: ' + ', '.join(top3)], tbl=res[['Модель', 'ROC-AUC', 'F1']])
slide('6. Висновки', [f'Модель знаходить покупців, які не повернуться, краще за просте правило' if b['ROC-AUC'] > rule['ROC-AUC'] else 'Складні моделі майже не кращі за просте правило за давністю',
      'Магазин може щомісяця вибирати покупців з найменшою ймовірністю повернення', 'Обмеження: один магазин, два роки, немає даних про сайт і розсилки',
      'Код і ноутбуки — у репозиторії GitHub; ШІ-асистент Claude використано для чернеток коду і тексту'], pic='importance.png')
p.save(REP/'Prezentatsiya_Danylchuk.pptx'); print('OK', REP/'Prezentatsiya_Danylchuk.pptx')
