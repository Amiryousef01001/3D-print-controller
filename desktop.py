#!/usr/bin/env python3
"""Desktop shell for PrintCTL. The HTTP service is private to this process and localhost."""
import argparse
import sys
import threading
from http.server import ThreadingHTTPServer

from PySide6.QtCore import QTimer, QUrl
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QApplication, QMainWindow, QMessageBox
from PySide6.QtWebEngineCore import QWebEngineUrlRequestInterceptor
from PySide6.QtWebEngineWidgets import QWebEngineView

import server


class LocalOnly(QWebEngineUrlRequestInterceptor):
    def __init__(self, port, parent=None):
        super().__init__(parent)
        self.port = port

    def interceptRequest(self, info):
        url = info.requestUrl()
        if url.scheme() not in ('http', 'https') or url.host() != '127.0.0.1' or url.port() != self.port:
            info.block(True)


class MainWindow(QMainWindow):
    def __init__(self, port, smoke_test=False):
        super().__init__()
        self.smoke_test = smoke_test
        self.setWindowTitle('PrintCTL')
        self.resize(1440, 900)
        self.setMinimumSize(840, 600)
        self.view = QWebEngineView(self)
        self.interceptor = LocalOnly(port, self)
        self.view.page().profile().setUrlRequestInterceptor(self.interceptor)
        self.view.page().setBackgroundColor(QColor('#0c0e10'))
        self.setCentralWidget(self.view)
        if smoke_test:
            self.view.loadFinished.connect(self.smoke_loaded)
        self.view.load(QUrl(f'http://127.0.0.1:{port}/'))

    def smoke_loaded(self, ok):
        if not ok:
            print('Desktop page failed to load', file=sys.stderr, flush=True)
            QApplication.exit(1)
            return
        def check(title):
            success = isinstance(title, str) and 'PrintCTL' in title
            print('Desktop page:', title, flush=True)
            QApplication.exit(0 if success else 1)
        self.view.page().runJavaScript('document.title', check)

    def closeEvent(self, event):
        if not self.smoke_test and server.state.get('connected'):
            answer = QMessageBox.warning(self, 'Disconnect printer?',
                'Closing PrintCTL disconnects the serial port. It does not turn off the printer or its heaters. Close anyway?',
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No)
            if answer != QMessageBox.StandardButton.Yes:
                event.ignore()
                return
        event.accept()


def main():
    parser = argparse.ArgumentParser(description='PrintCTL desktop')
    parser.add_argument('--smoke-test', action='store_true', help=argparse.SUPPRESS)
    args = parser.parse_args()
    app = QApplication([sys.argv[0]])
    httpd = ThreadingHTTPServer(('127.0.0.1', 0), server.Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    window = MainWindow(httpd.server_port, args.smoke_test)
    window.show()
    if args.smoke_test:
        QTimer.singleShot(20000, lambda: QApplication.exit(1))
    try:
        return app.exec()
    finally:
        if server.connection:
            server.connection.close()
        httpd.shutdown()
        httpd.server_close()


if __name__ == '__main__':
    sys.exit(main())
