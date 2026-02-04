STYLE_SHEET = """
* {
    font-family: "Segoe UI";
    font-size: 13px;
}

QWidget {
    background: #0b0d12;
    color: #e9ecf1;
}

/* ===== Layout blocks ===== */
QFrame#AppShell {
    background: #0b0d12;
}

QFrame#Sidebar {
    background: #0f121a;
    border-right: 1px solid #1e2433;
}

QFrame#Topbar {
    background: #0b0d12;
    border-bottom: 1px solid #1e2433;
}

QFrame#Page {
    background: transparent;
}

QFrame#Card {
    background: #121725;
    border: 1px solid #1f2740;
    border-radius: 18px;
}

/* ===== Typography ===== */
QLabel#AppTitle {
    font-size: 16px;
    font-weight: 700;
    color: #ffffff;
}

QLabel#H1 {
    font-size: 22px;
    font-weight: 800;
    color: #ffffff;
}

QLabel#H2 {
    font-size: 13px;
    font-weight: 600;
    color: #cfd6e6;
}

QLabel#Muted {
    font-size: 12px;
    color: #99a4bd;
}

/* ===== Inputs ===== */
QLineEdit, QTextEdit {
    background: #0d1220;
    border: 1px solid #232c45;
    border-radius: 12px;
    padding: 10px 12px;
}

QLineEdit:focus, QTextEdit:focus {
    border: 1px solid #5b8cff;
}

/* ===== Buttons ===== */
QPushButton {
    background: #5b8cff;
    border: none;
    border-radius: 12px;
    padding: 10px 14px;
    font-weight: 700;
    color: #ffffff;
}

QPushButton:hover { background: #4e7df0; }
QPushButton:pressed { background: #416ad3; }

QPushButton:disabled {
    background: #2a3042;
    color: #8b93aa;
}

QPushButton#Ghost {
    background: transparent;
    border: 1px solid #232c45;
    color: #d7dcef;
    font-weight: 600;
}

QPushButton#Ghost:hover {
    background: #151c2d;
}

QPushButton#Danger {
    background: #d94b4b;
}
QPushButton#Danger:hover { background: #c64242; }

/* Sidebar nav buttons */
QPushButton#NavBtn {
    text-align: left;
    padding: 10px 12px;
    border-radius: 12px;
    background: transparent;
    border: 1px solid transparent;
    color: #cfd6e6;
    font-weight: 650;
}

QPushButton#NavBtn:hover {
    background: #151c2d;
    border: 1px solid #232c45;
}

QPushButton#NavBtn[active="true"] {
    background: #121a2f;
    border: 1px solid #2a3a66;
    color: #ffffff;
}

/* Log */
QTextEdit#Log {
    background: #0d1220;
}

/* Small badges */
QLabel#BadgeOk {
    background: #15331f;
    border: 1px solid #2b6a43;
    color: #a8f0c2;
    padding: 4px 8px;
    border-radius: 999px;
    font-weight: 700;
}

QLabel#BadgeWarn {
    background: #322615;
    border: 1px solid #6a4b2b;
    color: #ffd39a;
    padding: 4px 8px;
    border-radius: 999px;
    font-weight: 700;
}
"""
