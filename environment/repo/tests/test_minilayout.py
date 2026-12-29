"""WPT-style geometry, CSS cascade, Flexbox, and incremental relayout tests for MiniLayoutEngine."""

from __future__ import annotations

from minilayout import (
    LayoutBox,
    Node,
    RelayoutEngine,
    compute_specificity,
    layout_document,
    parse_css,
    parse_html,
)

TOL = 0.5


def _assert_box_close(
    box: LayoutBox | None,
    *,
    x: float | None = None,
    y: float | None = None,
    width: float | None = None,
    height: float | None = None,
) -> None:
    assert box is not None, "Expected LayoutBox but got None"
    if x is not None:
        assert abs(box.x - x) <= TOL, f"{box.node.node_id}: x={box.x} != {x}"
    if y is not None:
        assert abs(box.y - y) <= TOL, f"{box.node.node_id}: y={box.y} != {y}"
    if width is not None:
        assert abs(box.width - width) <= TOL, f"{box.node.node_id}: width={box.width} != {width}"
    if height is not None:
        assert abs(box.height - height) <= TOL, f"{box.node.node_id}: height={box.height} != {height}"


def _assert_trees_geometrically_equal(a: LayoutBox, b: LayoutBox) -> None:
    assert a.node.uid == b.node.uid
    assert abs(a.x - b.x) <= TOL, f"uid={a.node.uid}: x {a.x} != {b.x}"
    assert abs(a.y - b.y) <= TOL, f"uid={a.node.uid}: y {a.y} != {b.y}"
    assert abs(a.width - b.width) <= TOL, f"uid={a.node.uid}: w {a.width} != {b.width}"
    assert abs(a.height - b.height) <= TOL, f"uid={a.node.uid}: h {a.height} != {b.height}"
    assert a.style.color == b.style.color, f"uid={a.node.uid}: color {a.style.color} != {b.style.color}"
    assert abs(a.style.font_size - b.style.font_size) <= TOL
    assert len(a.children) == len(b.children)
    for ca, cb in zip(a.children, b.children, strict=True):
        _assert_trees_geometrically_equal(ca, cb)


def _find_node_by_id(root: Node, target_id: str) -> Node:
    for node in root.iter_preorder():
        if node.node_id == target_id:
            return node
    raise KeyError(f"Node not found: {target_id}")


# ---------------------------------------------------------------------------
# Group 1: 10 Baseline Block-Flow & HTML/CSS Parser Tests (PASS on baseline)
# ---------------------------------------------------------------------------


def test_baseline_01_parse_html_structure() -> None:
    html = (
        '<div id="app" class="shell dark">'
        '<section id="main">'
        '<p id="lead" class="lead" style="color: #112233">Hello World</p>'
        "</section></div>"
    )
    root = parse_html(html)
    assert root.tag == "div"
    assert root.node_id == "app"
    assert root.classes == ("shell", "dark")
    assert len(root.children) == 1
    sec = root.children[0]
    assert sec.parent is root
    lead = sec.children[0]
    assert lead.parent is sec
    assert lead.text == "Hello World"
    uids = [n.uid for n in root.iter_preorder()]
    assert len(uids) == 3 and len(set(uids)) == 3 and all(uids)


def test_baseline_02_parse_css_rules_and_comments() -> None:
    css = """
    /* Base typography and box styles */
    .alpha, .beta {
        width: 120px;
        padding: 8px 12px;
    }
    #panel { height: 64px; /* inline comment */ }
    """
    rules = parse_css(css)
    assert len(rules) == 3
    assert [r.selector for r in rules] == [".alpha", ".beta", "#panel"]
    assert [r.order for r in rules] == [0, 1, 2]
    assert rules[0].declarations[0].prop == "width"
    assert rules[2].declarations[0].value == "64px"


def test_baseline_03_block_default_full_width() -> None:
    root = parse_html(
        '<div id="page"><div id="box" style="margin: 0 20px; height: 40px;"></div></div>'
    )
    box, _ = layout_document(root, [], 800, 600)
    _assert_box_close(box, x=0.0, y=0.0, width=800.0, height=40.0)
    _assert_box_close(box.find_by_id("box"), x=20.0, y=0.0, width=760.0, height=40.0)


def test_baseline_04_block_explicit_dimensions_and_clamping() -> None:
    root = parse_html(
        '<div id="root">'
        '<div id="a" style="width: 50px; min-width: 120px; height: 300px; max-height: 90px;"></div>'
        '<div id="b" style="width: 500px; max-width: 240px; height: 10px; min-height: 45px;"></div>'
        "</div>"
    )
    box, _ = layout_document(root, [], 800, 600)
    _assert_box_close(box.find_by_id("a"), x=0.0, y=0.0, width=120.0, height=90.0)
    _assert_box_close(box.find_by_id("b"), x=0.0, y=90.0, width=240.0, height=45.0)


def test_baseline_05_block_vertical_stacking() -> None:
    root = parse_html(
        '<div id="stack">'
        '<div id="r1" style="height: 30px;"></div>'
        '<div id="r2" style="height: 50px;"></div>'
        '<div id="r3" style="height: 20px;"></div>'
        "</div>"
    )
    box, _ = layout_document(root, [], 640, 480)
    _assert_box_close(box.find_by_id("r1"), x=0.0, y=0.0, width=640.0, height=30.0)
    _assert_box_close(box.find_by_id("r2"), x=0.0, y=30.0, width=640.0, height=50.0)
    _assert_box_close(box.find_by_id("r3"), x=0.0, y=80.0, width=640.0, height=20.0)
    _assert_box_close(box, height=100.0)


def test_baseline_06_block_margins_and_padding() -> None:
    root = parse_html(
        '<div id="wrap" style="width: 400px; padding: 10px 20px;">'
        '<div id="c1" style="margin: 5px 10px; height: 30px;"></div>'
        '<div id="c2" style="margin: 8px 0 4px 0; height: 25px;"></div>'
        "</div>"
    )
    box, _ = layout_document(root, [], 800, 600)
    _assert_box_close(box, x=0.0, y=0.0, width=400.0, height=97.0)
    _assert_box_close(box.find_by_id("c1"), x=30.0, y=15.0, width=340.0, height=30.0)
    _assert_box_close(box.find_by_id("c2"), x=20.0, y=58.0, width=360.0, height=25.0)


def test_baseline_07_block_auto_height_wraps_children() -> None:
    root = parse_html(
        '<div id="list">'
        '<div class="row"></div>'
        '<div class="row"></div>'
        '<div class="row"></div>'
        '<div class="row"></div>'
        "</div>"
    )
    rules = parse_css(".row { height: 25px; margin-bottom: 10px; }")
    box, _ = layout_document(root, rules, 500, 500)
    _assert_box_close(box, width=500.0, height=140.0)
    rows = box.find_all_by_class("row")
    assert len(rows) == 4
    _assert_box_close(rows[3], y=105.0, height=25.0)


def test_baseline_08_nested_block_containers() -> None:
    root = parse_html(
        '<div id="outer" style="padding: 12px;">'
        '<div id="mid" style="padding: 8px; margin-top: 6px;">'
        '<div id="inner" style="height: 40px; margin: 4px;"></div>'
        "</div></div>"
    )
    box, _ = layout_document(root, [], 600, 400)
    _assert_box_close(box, x=0.0, y=0.0, width=600.0, height=94.0)
    _assert_box_close(box.find_by_id("mid"), x=12.0, y=18.0, width=576.0, height=64.0)
    _assert_box_close(box.find_by_id("inner"), x=24.0, y=30.0, width=552.0, height=40.0)


def test_baseline_09_display_none_excluded_from_flow() -> None:
    root = parse_html(
        '<div id="doc">'
        '<div id="a" style="height: 30px;"></div>'
        '<div id="gone" style="display: none; height: 200px;"></div>'
        '<div id="b" style="height: 40px;"></div>'
        "</div>"
    )
    box, _ = layout_document(root, [], 400, 400)
    assert len(box.children) == 2
    assert box.find_by_id("gone") is None
    _assert_box_close(box.find_by_id("b"), y=30.0, height=40.0)
    _assert_box_close(box, height=70.0)


def test_baseline_10_text_leaf_uses_font_size_height() -> None:
    root = parse_html(
        '<div id="doc">'
        '<p id="t1">Line one</p>'
        '<p id="t2" style="font-size: 24px;">Line two</p>'
        "</div>"
    )
    box, _ = layout_document(root, [], 400, 400)
    _assert_box_close(box.find_by_id("t1"), y=0.0, height=16.0)
    _assert_box_close(box.find_by_id("t2"), y=16.0, height=24.0)
    _assert_box_close(box, height=40.0)


# ---------------------------------------------------------------------------
# Group 2: 14 Expert Feature Tests (FAIL on baseline, PASS on solution)
# ---------------------------------------------------------------------------


def test_feature_01_specificity_id_class_tag_ordering() -> None:
    assert compute_specificity("*") == (0, 0, 0)
    assert compute_specificity("div") == (0, 0, 1)
    assert compute_specificity(".card") == (0, 1, 0)
    assert compute_specificity("#hero") == (1, 0, 0)
    assert compute_specificity("section#hero.card.featured > div.body span") == (1, 3, 3)

    css = """
    #target { width: 320px; }
    .box { width: 200px; height: 40px; }
    div { width: 100px; height: 20px; }
    """
    root = parse_html(
        '<div id="wrap">'
        '<div id="target" class="box"></div>'
        '<div id="cls" class="box"></div>'
        '<div id="plain"></div>'
        "</div>"
    )
    box, _ = layout_document(root, parse_css(css), 800, 600)
    _assert_box_close(box.find_by_id("target"), width=320.0, height=40.0)
    _assert_box_close(box.find_by_id("cls"), width=200.0, height=40.0)
    _assert_box_close(box.find_by_id("plain"), width=100.0, height=20.0)


def test_feature_02_compound_and_combinator_selectors() -> None:
    css = """
    div.card { width: 200px; height: 40px; }
    div.card.featured { width: 280px; }
    #nav > .item { height: 50px; }
    #nav .label { color: #336699; }
    """
    root = parse_html(
        '<div id="nav">'
        '<div id="direct" class="item"><span id="lbl1" class="label">A</span></div>'
        '<div id="holder"><div id="nested" class="item"><span id="lbl2" class="label">B</span></div></div>'
        '<div id="c1" class="card"></div>'
        '<div id="c2" class="card featured"></div>'
        "</div>"
    )
    box, _ = layout_document(root, parse_css(css), 800, 600)
    _assert_box_close(box.find_by_id("direct"), height=50.0)
    _assert_box_close(box.find_by_id("nested"), height=16.0)
    lbl1 = box.find_by_id("lbl1")
    lbl2 = box.find_by_id("lbl2")
    assert lbl1 is not None and lbl1.style.color == "#336699"
    assert lbl2 is not None and lbl2.style.color == "#336699"
    _assert_box_close(box.find_by_id("c1"), width=200.0, height=40.0)
    _assert_box_close(box.find_by_id("c2"), width=280.0, height=40.0)


def test_feature_03_source_order_tiebreak_and_inline_override() -> None:
    css = """
    .panel { width: 150px; height: 40px; }
    .active { width: 260px; }
    #hero.panel.active { width: 400px; }
    """
    root = parse_html(
        '<div id="root">'
        '<div id="p1" class="panel active"></div>'
        '<div id="hero" class="panel active" style="width: 180px;"></div>'
        "</div>"
    )
    box, _ = layout_document(root, parse_css(css), 800, 600)
    _assert_box_close(box.find_by_id("p1"), width=260.0, height=40.0)
    _assert_box_close(box.find_by_id("hero"), width=180.0, height=40.0)


def test_feature_04_cascade_inheritance_color_and_font_size() -> None:
    css = """
    #root { color: #224466; font-size: 20px; padding: 10px; }
    #mid { color: #aa1122; }
    """
    root = parse_html(
        '<div id="root">'
        '<div id="mid"><p id="leaf">Inherited text</p></div>'
        '<p id="sib">Root text</p>'
        "</div>"
    )
    box, _ = layout_document(root, parse_css(css), 600, 400)
    leaf = box.find_by_id("leaf")
    sib = box.find_by_id("sib")
    mid = box.find_by_id("mid")
    assert leaf is not None and sib is not None and mid is not None
    assert leaf.style.color == "#aa1122"
    assert abs(leaf.style.font_size - 20.0) <= TOL
    _assert_box_close(leaf, height=20.0)
    assert sib.style.color == "#224466"
    assert abs(sib.style.font_size - 20.0) <= TOL
    _assert_box_close(sib, height=20.0)
    assert mid.style.padding_top == 0.0
    assert leaf.style.padding_top == 0.0


def test_feature_05_flex_row_grow_distribution() -> None:
    css = """
    #row { display: flex; flex-direction: row; width: 500px; column-gap: 20px; }
    .item { flex-basis: 60px; height: 40px; }
    #a { flex-grow: 1; }
    #b { flex-grow: 2; }
    #c { flex-grow: 1; }
    """
    root = parse_html(
        '<div id="row">'
        '<div id="a" class="item"></div>'
        '<div id="b" class="item"></div>'
        '<div id="c" class="item"></div>'
        "</div>"
    )
    box, _ = layout_document(root, parse_css(css), 800, 600)
    _assert_box_close(box.find_by_id("a"), x=0.0, y=0.0, width=130.0, height=40.0)
    _assert_box_close(box.find_by_id("b"), x=150.0, y=0.0, width=200.0, height=40.0)
    _assert_box_close(box.find_by_id("c"), x=370.0, y=0.0, width=130.0, height=40.0)


def test_feature_06_flex_row_shrink_with_min_width_clamping() -> None:
    css = """
    #shrink { display: flex; flex-direction: row; width: 300px; }
    .s { width: 200px; flex-shrink: 1; height: 30px; }
    #s1 { min-width: 150px; }
    #grow { display: flex; flex-direction: row; width: 400px; }
    .g { flex: 1; height: 30px; }
    #g1 { max-width: 100px; }
    """
    root = parse_html(
        '<div id="page">'
        '<div id="shrink">'
        '<div id="s1" class="s"></div>'
        '<div id="s2" class="s"></div>'
        '<div id="s3" class="s"></div>'
        "</div>"
        '<div id="grow">'
        '<div id="g1" class="g"></div>'
        '<div id="g2" class="g"></div>'
        '<div id="g3" class="g"></div>'
        "</div></div>"
    )
    box, _ = layout_document(root, parse_css(css), 800, 600)
    _assert_box_close(box.find_by_id("s1"), x=0.0, width=150.0)
    _assert_box_close(box.find_by_id("s2"), x=150.0, width=75.0)
    _assert_box_close(box.find_by_id("s3"), x=225.0, width=75.0)
    _assert_box_close(box.find_by_id("g1"), x=0.0, width=100.0)
    _assert_box_close(box.find_by_id("g2"), x=100.0, width=150.0)
    _assert_box_close(box.find_by_id("g3"), x=250.0, width=150.0)


def test_feature_07_flex_column_direction_and_grow() -> None:
    css = """
    #col {
        display: flex;
        flex-direction: column;
        width: 300px;
        height: 420px;
        row-gap: 10px;
        align-items: stretch;
    }
    #hdr { height: 60px; }
    #main { flex-grow: 1; flex-basis: 0px; }
    #ftr { height: 40px; }
    """
    root = parse_html(
        '<div id="col">'
        '<div id="hdr"></div>'
        '<div id="main"></div>'
        '<div id="ftr"></div>'
        "</div>"
    )
    box, _ = layout_document(root, parse_css(css), 800, 600)
    _assert_box_close(box.find_by_id("hdr"), x=0.0, y=0.0, width=300.0, height=60.0)
    _assert_box_close(box.find_by_id("main"), x=0.0, y=70.0, width=300.0, height=300.0)
    _assert_box_close(box.find_by_id("ftr"), x=0.0, y=380.0, width=300.0, height=40.0)


def test_feature_08_flex_wrap_multiline_with_gaps() -> None:
    css = """
    #wrap {
        display: flex;
        flex-direction: row;
        flex-wrap: wrap;
        width: 260px;
        row-gap: 12px;
        column-gap: 10px;
        align-items: flex-start;
    }
    #i1 { width: 120px; height: 30px; }
    #i2 { width: 120px; height: 50px; }
    #i3 { width: 100px; height: 40px; }
    #i4 { width: 140px; height: 25px; }
    #i5 { width: 80px; height: 35px; }
    """
    root = parse_html(
        '<div id="wrap">'
        '<div id="i1"></div><div id="i2"></div><div id="i3"></div>'
        '<div id="i4"></div><div id="i5"></div>'
        "</div>"
    )
    box, _ = layout_document(root, parse_css(css), 800, 600)
    _assert_box_close(box, width=260.0, height=149.0)
    _assert_box_close(box.find_by_id("i1"), x=0.0, y=0.0, width=120.0, height=30.0)
    _assert_box_close(box.find_by_id("i2"), x=130.0, y=0.0, width=120.0, height=50.0)
    _assert_box_close(box.find_by_id("i3"), x=0.0, y=62.0, width=100.0, height=40.0)
    _assert_box_close(box.find_by_id("i4"), x=110.0, y=62.0, width=140.0, height=25.0)
    _assert_box_close(box.find_by_id("i5"), x=0.0, y=114.0, width=80.0, height=35.0)


def test_feature_09_justify_content_all_five_modes() -> None:
    cases = [
        ("flex-start", (0.0, 60.0, 120.0)),
        ("flex-end", (220.0, 280.0, 340.0)),
        ("center", (110.0, 170.0, 230.0)),
        ("space-between", (0.0, 170.0, 340.0)),
        ("space-around", (36.67, 170.0, 303.33)),
    ]
    for mode, expected_xs in cases:
        css = f"""
        #row {{ display: flex; width: 400px; justify-content: {mode}; }}
        .it {{ width: 60px; height: 20px; }}
        """
        root = parse_html(
            '<div id="row">'
            '<div id="a" class="it"></div>'
            '<div id="b" class="it"></div>'
            '<div id="c" class="it"></div>'
            "</div>"
        )
        box, _ = layout_document(root, parse_css(css), 800, 600)
        for nid, exp_x in zip(("a", "b", "c"), expected_xs, strict=True):
            _assert_box_close(box.find_by_id(nid), x=exp_x, y=0.0, width=60.0, height=20.0)


def test_feature_10_align_items_all_four_modes() -> None:
    cases = [
        ("flex-start", 10.0, 10.0, 30.0),
        ("center", 40.0, 35.0, 30.0),
        ("flex-end", 70.0, 60.0, 30.0),
        ("stretch", 10.0, 10.0, 80.0),
    ]
    for mode, a_y, b_y, b_h in cases:
        css = f"""
        #row {{ display: flex; width: 300px; height: 100px; padding: 10px 0; align-items: {mode}; }}
        #a {{ width: 80px; height: 20px; }}
        #b {{ width: 80px; }}
        #b-inner {{ height: 30px; }}
        """
        root = parse_html(
            '<div id="row">'
            '<div id="a"></div>'
            '<div id="b"><div id="b-inner"></div></div>'
            "</div>"
        )
        box, _ = layout_document(root, parse_css(css), 800, 600)
        _assert_box_close(box.find_by_id("a"), x=0.0, y=a_y, width=80.0, height=20.0)
        _assert_box_close(box.find_by_id("b"), x=80.0, y=b_y, width=80.0, height=b_h)


def test_feature_11_nested_flex_inside_block_and_flex_inside_flex() -> None:
    css = """
    #page { width: 800px; padding: 20px; }
    #nav {
        display: flex;
        height: 50px;
        justify-content: space-between;
        align-items: center;
        margin-bottom: 20px;
    }
    #brand { width: 120px; height: 30px; }
    #actions { display: flex; width: 170px; column-gap: 10px; }
    .btn { width: 80px; height: 24px; }
    #body { display: flex; column-gap: 20px; align-items: flex-start; }
    #sidebar { width: 200px; height: 220px; }
    #grid {
        flex-grow: 1;
        flex-basis: 0px;
        display: flex;
        flex-wrap: wrap;
        gap: 20px;
        align-items: flex-start;
    }
    .card { width: 260px; height: 80px; }
    """
    root = parse_html(
        '<div id="page">'
        '<div id="nav">'
        '<div id="brand"></div>'
        '<div id="actions"><div id="btn1" class="btn"></div><div id="btn2" class="btn"></div></div>'
        "</div>"
        '<div id="body">'
        '<div id="sidebar"></div>'
        '<div id="grid">'
        '<div id="card1" class="card"></div><div id="card2" class="card"></div>'
        '<div id="card3" class="card"></div><div id="card4" class="card"></div>'
        "</div></div></div>"
    )
    box, _ = layout_document(root, parse_css(css), 1024, 768)
    _assert_box_close(box, x=0.0, y=0.0, width=800.0, height=330.0)
    _assert_box_close(box.find_by_id("brand"), x=20.0, y=30.0, width=120.0, height=30.0)
    _assert_box_close(box.find_by_id("btn1"), x=610.0, y=33.0, width=80.0, height=24.0)
    _assert_box_close(box.find_by_id("btn2"), x=700.0, y=33.0, width=80.0, height=24.0)
    _assert_box_close(box.find_by_id("sidebar"), x=20.0, y=90.0, width=200.0, height=220.0)
    _assert_box_close(box.find_by_id("grid"), x=240.0, y=90.0, width=540.0, height=180.0)
    _assert_box_close(box.find_by_id("card1"), x=240.0, y=90.0, width=260.0, height=80.0)
    _assert_box_close(box.find_by_id("card2"), x=520.0, y=90.0, width=260.0, height=80.0)
    _assert_box_close(box.find_by_id("card3"), x=240.0, y=190.0, width=260.0, height=80.0)
    _assert_box_close(box.find_by_id("card4"), x=520.0, y=190.0, width=260.0, height=80.0)


def _build_section_tree(num_sections: int, *, fixed_height: bool) -> tuple[Node, str]:
    sections_html: list[str] = []
    for s in range(num_sections):
        sections_html.append(
            f'<div id="sec-{s}" class="section">'
            f'<div id="sec-{s}-p0" class="panel">'
            f'<p id="sec-{s}-p0-l0" class="leaf">Text {s}.0</p>'
            f'<p id="sec-{s}-p0-l1" class="leaf">Text {s}.1</p>'
            f"</div>"
            f'<div id="sec-{s}-p1" class="panel">'
            f'<p id="sec-{s}-p1-l0" class="leaf">Text {s}.2</p>'
            f'<p id="sec-{s}-p1-l1" class="leaf">Text {s}.3</p>'
            f"</div></div>"
        )
    html = f'<div id="app">{"".join(sections_html)}</div>'
    sec_height = "height: 100px;" if fixed_height else ""
    css = f"""
    #app {{ width: 800px; color: #111111; font-size: 16px; }}
    .section {{ display: flex; column-gap: 10px; {sec_height} align-items: flex-start; }}
    .panel {{ width: 300px; }}
    .leaf {{ height: 30px; }}
    """
    return parse_html(html), css


def test_feature_12_relayout_clean_sibling_subtrees_unvisited() -> None:
    root, css = _build_section_tree(8, fixed_height=True)
    rules = parse_css(css)
    total_nodes = sum(1 for _ in root.iter_preorder())
    assert total_nodes == 57

    engine = RelayoutEngine(root, rules, 800, 1200)
    _, initial_stats = engine.layout()
    assert initial_stats.nodes_visited == total_nodes

    target_leaf = _find_node_by_id(root, "sec-0-p0-l0")
    engine.set_inline_style(target_leaf, "width: 140px; height: 35px;")
    inc_box, inc_stats = engine.layout()

    fresh_box, _ = layout_document(root, rules, 800, 1200)
    _assert_trees_geometrically_equal(inc_box, fresh_box)

    clean_ids = {
        n.node_id
        for s in range(1, 8)
        for n in _find_node_by_id(root, f"sec-{s}").iter_preorder()
    }
    clean_subtree_visits = sum(1 for vid in inc_stats.visited_ids if vid in clean_ids)
    assert clean_subtree_visits == 0, f"Clean sibling subtrees visited: {inc_stats.visited_ids}"
    assert inc_stats.nodes_visited <= int(total_nodes * 0.25)
    assert inc_stats.reused_subtrees >= 7


def test_feature_13_relayout_shifted_sibling_preserves_geometry_and_skips_revisit() -> None:
    root, css = _build_section_tree(6, fixed_height=False)
    rules = parse_css(css)
    total_nodes = sum(1 for _ in root.iter_preorder())
    assert total_nodes == 43

    engine = RelayoutEngine(root, rules, 800, 1200)
    first_box, _ = engine.layout()
    _assert_box_close(first_box.find_by_id("sec-1"), y=60.0)
    _assert_box_close(first_box.find_by_id("sec-5"), y=300.0)

    target_leaf = _find_node_by_id(root, "sec-0-p0-l0")
    engine.set_inline_style(target_leaf, "height: 70px;")
    inc_box, inc_stats = engine.layout()

    fresh_box, _ = layout_document(root, rules, 800, 1200)
    _assert_trees_geometrically_equal(inc_box, fresh_box)
    _assert_box_close(inc_box.find_by_id("sec-1"), y=100.0)
    _assert_box_close(inc_box.find_by_id("sec-5"), y=340.0)
    _assert_box_close(inc_box.find_by_id("sec-5-p0-l1"), y=370.0)

    clean_ids = {
        n.node_id
        for s in range(1, 6)
        for n in _find_node_by_id(root, f"sec-{s}").iter_preorder()
    }
    clean_subtree_visits = sum(1 for vid in inc_stats.visited_ids if vid in clean_ids)
    assert clean_subtree_visits == 0
    assert inc_stats.nodes_visited <= int(total_nodes * 0.25)
    assert inc_stats.reused_subtrees >= 5


def test_feature_14_relayout_inherited_style_propagates_to_branch_only() -> None:
    sections_html = [
        f'<div id="sec-{s}" class="section">'
        f'<div id="sec-{s}-wrap"><p id="sec-{s}-t0">A</p><p id="sec-{s}-t1">B</p></div>'
        f'<div id="sec-{s}-foot"><p id="sec-{s}-t2">C</p></div>'
        f"</div>"
        for s in range(6)
    ]
    root = parse_html(f'<div id="app">{"".join(sections_html)}</div>')
    rules = parse_css("#app { width: 600px; color: #111111; font-size: 16px; }")
    total_nodes = sum(1 for _ in root.iter_preorder())
    assert total_nodes == 37

    engine = RelayoutEngine(root, rules, 600, 1200)
    engine.layout()

    sec2 = _find_node_by_id(root, "sec-2")
    engine.set_inline_style(sec2, "color: #cc3300; font-size: 24px;")
    inc_box, inc_stats = engine.layout()

    fresh_box, _ = layout_document(root, rules, 600, 1200)
    _assert_trees_geometrically_equal(inc_box, fresh_box)

    for tid in ("sec-2-t0", "sec-2-t1", "sec-2-t2"):
        leaf_box = inc_box.find_by_id(tid)
        assert leaf_box is not None
        assert leaf_box.style.color == "#cc3300"
        assert abs(leaf_box.style.font_size - 24.0) <= TOL
        _assert_box_close(leaf_box, height=24.0)

    clean_ids = {
        n.node_id
        for s in (0, 1, 3, 4, 5)
        for n in _find_node_by_id(root, f"sec-{s}").iter_preorder()
    }
    clean_subtree_visits = sum(1 for vid in inc_stats.visited_ids if vid in clean_ids)
    assert clean_subtree_visits == 0
    assert inc_stats.nodes_visited <= int(total_nodes * 0.25)
    assert inc_stats.reused_subtrees >= 5
