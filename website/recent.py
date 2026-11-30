"""Presentation of completed experiments, separate from adopted policies."""
import html
import json
from pathlib import Path

from result_data import percent

STUDIES = json.loads((Path(__file__).parent / 'inputs/recent-research.json').read_text(encoding='utf-8'))['studies']
IDEAS = {
    110: 'Один раз попробовать ранний сухой выход, который убирает одну цель и оставляет продолжение. Если безопасный план не найден, использовать каталог.',
    113: 'После размещения выхода и сбора снаряжения предпочитать меньше открытых тоннелей среди близких по V4 ходов с ненулевой поддержкой каталога.',
    127: 'После выхода и сбора снаряжения оценивать оставшиеся тоннели и воду общей графовой нижней оценкой работы. Разрешено только одно фактическое отклонение от каталога.',
    129: 'Уточнить графовую оценку: вода связана с соседней целью только при наличии направленного к ней тоннеля. Остальные ограничения варианта 127 сохранены.',
    131: 'Не считать две соседние тоннельные цели одной задачей, если ни одна сухая карта каталога не подходит к уже занятым соседям.',
    133: 'Когда несколько ходов уже улучшают оценку оставшейся работы одинаково, предпочитать меньше целевых клеток и воды.',
}


def control_label(study):
    return 'Контроль: стратегия 129' if study.get('control_number') == 129 else 'Контроль: каталог карт'


def control_source(study):
    return 'local129_port_cleanup_policy.py.txt' if study.get('control_number') == 129 else 'local92_catalog_baseline.py.txt'


def recent_links(prefix=''):
    return '<div class="stage-policies">' + ''.join(
        f'<a class="policy-link" href="{prefix}strategies/research-{s["number"]}.html"><strong>{html.escape(s["name"])}</strong><span>#{s["number"]} · {percent(s["wins_candidate"], s["pairs"])}</span></a>'
        for s in STUDIES) + '</div>'


def recent_results():
    sections = []
    for s in reversed(STUDIES):
        n = s['number']
        low, high = s['paired_risk_difference_95pct_interval']
        interval = f'{100 * low:+.2f} … {100 * high:+.2f}'
        diff = f'{100 * s["paired_win_difference"]:+.2f}'
        sections.append(f'''<article class="reading recent-study" id="recent-{n}">
        <p class="version">{s['date']} · #{n}</p><h3><a href="strategies/research-{n}.html">{html.escape(s['name'])} · {percent(s['wins_candidate'],s['pairs'])}</a></h3>
        <div class="score-pair"><div><span>Экспериментальный вариант</span><strong>{percent(s['wins_candidate'], s['pairs'])}</strong><span>{s['wins_candidate']} / {s['pairs']}</span></div>
        <div><span>{control_label(s)}</span><strong>{percent(s['wins_control'], s['pairs'])}</strong><span>{s['wins_control']} / {s['pairs']}</span></div></div>
        <p>{IDEAS[n]}</p><p>Превосходство не подтверждено; вариант не принят базовой стратегией.</p>
        {'<p>Во всём фиксированном наборе последовательности ходов кандидата и контроля совпали. Равные результаты здесь не доказывают равенство стратегий на других партиях.</p>' if n in (131,133) else ''}
        <details><summary>Условия, статистика и точный код</summary><div>
        <p>Текущая модель · 6 карт. Каждый процент рассчитан на число пар: одна партия на алгоритм в каждой паре. Наборы не объединяются.</p>
        <p>Seeds: <code>{s['seeds']}</code></p><p>Разница в процентных пунктах / 95%-й интервал:</p><p><code>{diff} / [{interval}]</code></p>
        <p>Точный двусторонний парный p: <code>{s['exact_two_sided_discordant_p']}</code></p>
        <p>Графовая оценка не является гарантией победы. Точный порядок выбора, ограничения и fallback заданы исходным кодом.</p>
        <p><a href="sources/{s['code_file']}">{s['class_name']}</a> · <a href="sources/{control_source(s)}">Замороженный код контроля</a></p>
        <p>SHA-256: <code>{s['policy_sha256']}</code></p><p>SHA-256 исходной сводки: <code>{s['source_summary_sha256']}</code></p>
        <p><a href="sources/recent-research.json">Агрегаты, seeds и версии исходников</a></p>
        <p>Сводки и исходники проверены по SHA-256. Сырые партии остаются в закрытом архиве владельца; сайт публикует агрегаты и замороженные политики.</p>
        </div></details></article>''')
    notes = '<section class="reading" id="archived-notes"><h3>Проверки сохранённых позиций без новых партий</h3><p>130: проверка формы сухих карт выявила отдельный пример изменения выбора на старой позиции. 132: сравнение способов разрешения равенства на сохранённых решениях помогло сформулировать вариант 133. Это подбор механизма, без оценки частоты побед.</p><p>134: среди 257 сохранённых решений 52 хода не проходят необходимую проверку одиночной цели, ещё семь — проверку совместимости пары целей. В ограниченных списках альтернатив не нашлось исправления для этих семи парных препятствий. Выборка состоит из прежних отклонений и не представляет все игровые позиции.</p><p>В этих проверках нет новых партий или новых seeds; проценты побед для них не рассчитываются.</p><a href="sources/research-notes.json">Происхождение дополнительных проверок</a></section>'
    return '<section id="recent"><h2>Последние завершённые проверки</h2><p>Обновлено 30 ноября 2026. Экспериментальные варианты не приняты базовыми стратегиями; разные проверки и контроли не объединяются.</p>' + ''.join(sections) + notes + '</section>'
