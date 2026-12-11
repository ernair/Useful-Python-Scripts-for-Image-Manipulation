"""
USIM Studio - Cross-Platform Single Instance Guard (Singleton Pattern)
======================================================================
Ensures only one instance of USIM Studio runs at a time using Qt's native 
QLocalServer and QLocalSocket IPC mechanism. If a second instance is launched, 
it signals the existing window to come to the foreground and exits cleanly.
"""

from PyQt6.QtCore import QObject, pyqtSignal
from PyQt6.QtNetwork import QLocalServer, QLocalSocket

class SingleInstanceGuard(QObject):
    """Application-level Singleton guard over local IPC sockets."""

    activate_requested = pyqtSignal()

    def __init__(self, app_key="USIM_Studio_SingleInstance_IPC", parent=None):
        super().__init__(parent)
        self.app_key = app_key
        self.server = None

    def is_another_instance_running(self):
        """Checks if an active USIM Studio instance is already listening.
        If found, sends an activation command and returns True.
        """
        socket = QLocalSocket(self)
        socket.connectToServer(self.app_key)
        if socket.waitForConnected(250):
            socket.write(b"ACTIVATE")
            socket.flush()
            socket.waitForBytesWritten(250)
            socket.disconnectFromServer()
            return True
        return False

    def start_listening(self):
        """Starts the local IPC server for the primary instance."""
        # Clean up any stale socket left behind after a crash or power loss
        QLocalServer.removeServer(self.app_key)
        self.server = QLocalServer(self)
        self.server.newConnection.connect(self._on_new_connection)
        self.server.listen(self.app_key)

    def _on_new_connection(self):
        client_socket = self.server.nextPendingConnection()
        if not client_socket:
            return
        if client_socket.waitForReadyRead(250):
            payload = bytes(client_socket.readAll()).decode("utf-8", errors="ignore")
            if "ACTIVATE" in payload:
                self.activate_requested.emit()
        client_socket.disconnectFromServer()
