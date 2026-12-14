import marimo

__generated_with = "0.10.0"
app = marimo.App(width="full", app_title="RC Drift DTS — Кожен з кожним")


@app.cell
def _():
    import marimo as mo
    import pandas as pd
    import random
    import io

    return io, mo, pd, random


@app.cell
def _(mo):
    # Стан застосунку:
    # pilots: список словників [{"id": int, "name": str, "seed": int | None}]
    # matches: словник { (id1, id2): winner_id | None }, де id1 < id2
    # schedule: список раундів [[(id1, id2), ...], ...]
    get_pilots, set_pilots = mo.state([])
    get_matches, set_matches = mo.state({})
    get_schedule, set_schedule = mo.state([])
    get_seeded, set_seeded = mo.state(False)
    return (
        get_matches,
        get_pilots,
        get_schedule,
        get_seeded,
        set_matches,
        set_pilots,
        set_schedule,
        set_seeded,
    )


@app.cell
def _():
    def generate_round_robin_schedule(pilots):
        """
        Генерує розклад 'кожен з кожним' за методом кола (алгоритм Бергера),
        щоб у кожному раунді кожен пілот їхав максимум 1 раз.
        """
        n = len(pilots)
        if n < 2:
            return []

        ids = [p["id"] for p in pilots]
        # Якщо непарна кількість — додаємо фіктивного суперника (bye)
        if n % 2 != 0:
            ids.append(None)

        num_p = len(ids)
        rounds = []
        rotation = ids[1:]

        for _ in range(num_p - 1):
            round_pairs = []
            current = [ids[0]] + rotation
            for i in range(num_p // 2):
                p1 = current[i]
                p2 = current[num_p - 1 - i]
                if p1 is not None and p2 is not None:
                    round_pairs.append((p1, p2))
            rounds.append(round_pairs)
            # Зсув елементів для наступного туру
            rotation = [rotation[-1]] + rotation[:-1]

        return rounds

    return (generate_round_robin_schedule,)


@app.cell
def _(mo):
    mo.md(
        """
        # 🏎️ RC Drift DTS — Турнірна сітка «Кожен з кожним»
        Регламент: **1 бал** за перемогу в парному заїзді, **0 балів** за поразку.
        """
    )
    return


@app.cell
def _(mo):
    # Елементи керування для додавання пілотів
    single_pilot_input = mo.ui.text(
        placeholder="Ім'я / нікнейм пілота...", label="Додати пілота вручну"
    )
    add_single_btn = mo.ui.run_button(label="➕ Додати", kind="neutral")

    bulk_paste_area = mo.ui.text_area(
        placeholder="Вставте стовпець імен з Excel (по одному в рядок)...",
        label="Швидка вставка з Excel (Ctrl+V)",
        rows=4,
    )
    add_bulk_btn = mo.ui.run_button(label="📋 Імпортувати список", kind="neutral")

    file_upload = mo.ui.file(
        filetypes=[".xlsx", ".xls", ".csv"],
        label="Або завантажте файл Excel / CSV (перший стовпець — пілоти)",
        multiple=False,
    )

    randomize_btn = mo.ui.run_button(
        label="🎲 Рандомний посів «як по квалі» та старт сітки", kind="success"
    )
    reset_all_btn = mo.ui.run_button(
        label="🗑️ Очистити все", kind="danger"
    )

    top_cutoff_input = mo.ui.number(
        start=1, stop=48, step=1, value=6, label="Зона проходу (Топ-N)"
    )

    return (
        add_bulk_btn,
        add_single_btn,
        bulk_paste_area,
        file_upload,
        randomize_btn,
        reset_all_btn,
        single_pilot_input,
        top_cutoff_input,
    )


@app.cell
def _(
    add_bulk_btn,
    add_single_btn,
    bulk_paste_area,
    file_upload,
    generate_round_robin_schedule,
    get_pilots,
    io,
    pd,
    random,
    randomize_btn,
    reset_all_btn,
    set_matches,
    set_pilots,
    set_schedule,
    set_seeded,
    single_pilot_input,
):
    # Логіка обробки кнопок реєстрації та жеребкування
    current_pilots = list(get_pilots())

    def _add_names(names_list):
        existing_names = {p["name"].strip().lower() for p in current_pilots}
        next_id = max([p["id"] for p in current_pilots], default=0) + 1
        added = False
        for raw_name in names_list:
            clean = str(raw_name).strip()
            if clean and clean.lower() not in existing_names:
                current_pilots.append(
                    {"id": next_id, "name": clean, "seed": next_id}
                )
                existing_names.add(clean.lower())
                next_id += 1
                added = True
        if added:
            set_pilots(current_pilots)
            set_schedule(generate_round_robin_schedule(current_pilots))

    # 1. Додавання одного пілота
    if add_single_btn.value and single_pilot_input.value.strip():
        _add_names([single_pilot_input.value])

    # 2. Вставка списком з буфера (Excel)
    if add_bulk_btn.value and bulk_paste_area.value.strip():
        lines = bulk_paste_area.value.splitlines()
        _add_names(lines)

    # 3. Завантаження файлу Excel/CSV
    if file_upload.value:
        uploaded = file_upload.value[0]
        try:
            if uploaded.name.endswith(".csv"):
                df_up = pd.read_csv(io.BytesIO(uploaded.contents), header=None)
            else:
                df_up = pd.read_excel(io.BytesIO(uploaded.contents), header=None)
            names_from_file = df_up.iloc[:, 0].dropna().tolist()
            # Пропускаємо заголовок, якщо він схожий на службовий
            if names_from_file and str(names_from_file[0]).lower() in {
                "пілот",
                "pilot",
                "name",
                "ім'я",
                "учасник",
            }:
                names_from_file = names_from_file[1:]
            _add_names(names_from_file)
        except Exception:
            pass

    # 4. Рандомний посів "як по квалі"
    if randomize_btn.value and len(current_pilots) >= 2:
        shuffled = list(current_pilots)
        random.shuffle(shuffled)
        for idx, p in enumerate(shuffled, start=1):
            p["seed"] = idx
        set_pilots(shuffled)
        set_matches({})
        set_schedule(generate_round_robin_schedule(shuffled))
        set_seeded(True)

    # 5. Повне очищення
    if reset_all_btn.value:
        set_pilots([])
        set_matches({})
        set_schedule([])
        set_seeded(False)

    return


@app.cell
def _(
    add_bulk_btn,
    add_single_btn,
    bulk_paste_area,
    file_upload,
    get_pilots,
    get_seeded,
    mo,
    randomize_btn,
    reset_all_btn,
    single_pilot_input,
    top_cutoff_input,
):
    pilots_now = get_pilots()
    total_p = len(pilots_now)
    total_battles = total_p * (total_p - 1) // 2 if total_p >= 2 else 0

    status_badge = (
        mo.callout(
            f"✅ Жеребкування проведено! Учасників: **{total_p}** | Всього батлів у групі: **{total_battles}** (по {max(0, total_p - 1)} на кожного).",
            kind="success",
        )
        if get_seeded() and total_p >= 2
        else mo.callout(
            f"👥 Зареєстровано пілотів: **{total_p}**. Додайте всіх учасників та натисніть «Рандомний посів», щоб сформувати черговість заїздів.",
            kind="info",
        )
    )

    registration_panel = mo.accordion(
        {
            "⚙️ Реєстрація пілотів, імпорт з Excel та жеребкування": mo.vstack(
                [
                    mo.hstack(
                        [
                            mo.vstack(
                                [
                                    mo.hstack(
                                        [single_pilot_input, add_single_btn],
                                        align="end",
                                    ),
                                    file_upload,
                                ]
                            ),
                            mo.vstack([bulk_paste_area, add_bulk_btn]),
                        ],
                        widths="equal",
                        gap=2,
                    ),
                    mo.hstack(
                        [randomize_btn, top_cutoff_input, reset_all_btn],
                        justify="start",
                        align="end",
                        gap=1.5,
                    ),
                ],
                gap=1,
            )
        },
        lazy=False,
    )

    mo.vstack([registration_panel, status_badge])
    return


@app.cell
def _(get_matches, get_pilots, get_schedule, mo, set_matches):
    # Генерація UI для кожного раунду та парного заїзду
    pilots_map = {p["id"]: p for p in get_pilots()}
    schedule = get_schedule()
    matches_state = get_matches()

    def make_pair_key(id_a, id_b):
        return (min(id_a, id_b), max(id_a, id_b))

    def set_winner(pair_key, winner_id):
        updated = dict(get_matches())
        updated[pair_key] = winner_id
        set_matches(updated)

    round_blocks = []
    if len(pilots_map) < 2:
        battles_ui = mo.md("*Додайте щонайменше 2 пілотів, щоб з'явилася сітка батлів.*")
    else:
        for r_idx, pairs in enumerate(schedule, start=1):
            pair_rows = []
            for p1_id, p2_id in pairs:
                p1 = pilots_map[p1_id]
                p2 = pilots_map[p2_id]
                pkey = make_pair_key(p1_id, p2_id)
                current_winner = matches_state.get(pkey)

                # Кнопки вибору переможця
                btn_p1 = mo.ui.button(
                    label=f"🏆 #{p1['seed']} {p1['name']}",
                    kind="success" if current_winner == p1_id else "neutral",
                    on_click=lambda _, k=pkey, w=p1_id: set_winner(k, w),
                )
                btn_p2 = mo.ui.button(
                    label=f"🏆 #{p2['seed']} {p2['name']}",
                    kind="success" if current_winner == p2_id else "neutral",
                    on_click=lambda _, k=pkey, w=p2_id: set_winner(k, w),
                )
                btn_clear = mo.ui.button(
                    label="↺",
                    kind="warn",
                    tooltip="Скинути результат заїзду",
                    on_click=lambda _, k=pkey: set_winner(k, None),
                )

                status_text = (
                    f"✅ **{pilots_map[current_winner]['name']}**"
                    if current_winner in pilots_map
                    else "⏳ Очікує"
                )

                pair_rows.append(
                    mo.hstack(
                        [
                            btn_p1,
                            mo.md("**VS**"),
                            btn_p2,
                            mo.md(status_text),
                            btn_clear,
                        ],
                        justify="space-between",
                        align="center",
                    )
                )

            round_blocks.append(
                mo.vstack(
                    [
                        mo.md(f"### Раунд {r_idx}"),
                        *pair_rows,
                        mo.md("---"),
                    ],
                    gap=0.5,
                )
            )
        battles_ui = mo.vstack(round_blocks)

    return (battles_ui,)


@app.cell
def _(get_matches, get_pilots, io, mo, pd, top_cutoff_input):
    # Підрахунок турнірної таблиці в реальному часі
    pilots_list = get_pilots()
    matches_dict = get_matches()
    cutoff = int(top_cutoff_input.value or 6)

    if not pilots_list:
        standings_ui = mo.md("*Турнірна таблиця порожня.*")
    else:
        stats = {
            p["id"]: {
                "seed": p["seed"],
                "name": p["name"],
                "wins": 0,
                "losses": 0,
                "played": 0,
                "points": 0,
            }
            for p in pilots_list
        }

        for (id1, id2), winner in matches_dict.items():
            if winner is not None and id1 in stats and id2 in stats:
                stats[id1]["played"] += 1
                stats[id2]["played"] += 1
                if winner == id1:
                    stats[id1]["wins"] += 1
                    stats[id1]["points"] += 1
                    stats[id2]["losses"] += 1
                elif winner == id2:
                    stats[id2]["wins"] += 1
                    stats[id2]["points"] += 1
                    stats[id1]["losses"] += 1

        # Сортування: 1) Бали (більше -> вище), 2) Перемоги, 3) Посів "як по квалі" (менший номер -> вище)
        sorted_pilots = sorted(
            stats.values(),
            key=lambda x: (-x["points"], -x["wins"], x["seed"]),
        )

        rows = []
        for rank, item in enumerate(sorted_pilots, start=1):
            zone = "🟢 Фінал / Далі" if rank <= cutoff else "⚪ -"
            rows.append(
                {
                    "Місце": rank,
                    "Квалі #": item["seed"],
                    "Пілот": item["name"],
                    "Бали": item["points"],
                    "В / П": f"{item['wins']} / {item['losses']}",
                    "Заїздів": f"{item['played']}/{max(0, len(pilots_list) - 1)}",
                    "Статус": zone,
                }
            )

        df_standings = pd.DataFrame(rows)

        # Кнопка завантаження підсумків у CSV
        csv_buf = io.StringIO()
        df_standings.to_csv(csv_buf, index=False)
        download_btn = mo.download(
            data=csv_buf.getvalue().encode("utf-8-sig"),
            filename="dts_standings.csv",
            mimetype="text/csv",
            label="📥 Завантажити таблицю (CSV для Excel)",
        )

        standings_ui = mo.vstack(
            [
                mo.md("### 📊 Турнірна таблиця (Live)"),
                mo.ui.table(df_standings, selection=None, pagination=False),
                mo.md(
                    "*При рівності балів вище стоїть пілот із кращим номером посіву («як по квалі»)*"
                ),
                download_btn,
            ],
            gap=0.75,
        )

    return (standings_ui,)


@app.cell
def _(battles_ui, mo, standings_ui):
    # Двоколонковий макет: зліва заїзди, справа сумарна таблиця балів
    mo.hstack(
        [
            mo.vstack([mo.md("## 🏁 Парні заїзди"), battles_ui]),
            standings_ui,
        ],
        widths=[1.4, 1],
        align="start",
        gap=2,
    )
    return


if __name__ == "__main__":
    app.run()
