# SPDX-License-Identifier: GPL-3.0-only
"""QQuick's software renderer can return opaque RGB32 for police scenes.
Render directly into a premultiplied alpha target, keeping scene damage between
frames. This works without a GPU context or a second desktop window.
"""
from PySide6.QtCore import QCoreApplication,QEvent,QUrl,QSizeF,Qt
from PySide6.QtGui import QImage
from PySide6.QtQuick import QQuickRenderControl,QQuickRenderTarget,QQuickWindow

class Canvas:
    def __init__(self,view):
        self.control=QQuickRenderControl()
        self.dirty=True
        self.control.sceneChanged.connect(self.changed)
        self.control.renderRequested.connect(self.changed)
        self.target=QQuickWindow(self.control)
        self.target.setColor(Qt.transparent)
        self.image=None
        view.rootObject().setParentItem(self.target.contentItem())

    def changed(self):
        self.dirty=True

    def render(self,view):
        self.dirty=False
        w,h=view.width(),view.height()
        if w<1 or h<1 or w>2560 or h>1440:return QImage()
        if self.image is None or (self.image.width(),self.image.height())!=(w,h):
            self.target.setGeometry(0,0,w,h)
            view.rootObject().setSize(QSizeF(w,h))
            image=QImage(w,h,QImage.Format_ARGB32_Premultiplied)
            image.fill(Qt.transparent)
            self.target.setRenderTarget(QQuickRenderTarget.fromPaintDevice(image))
            self.image=image
        self.control.polishItems()
        self.control.sync()
        self.control.render()
        return self.image

    def close(self,view):
        view.rootObject().setParentItem(view.contentItem())
        self.control.invalidate()
        self.target.setRenderTarget(QQuickRenderTarget())
        self.target.deleteLater()
        self.control.deleteLater()

def start(win):
    win.canvas=Canvas(win)

def transparent(win):
    return win.canvas.render(win)

def dispose(win):
    if getattr(win,'canvas',None):
        win.canvas.close(win)
    win.setSource(QUrl())
    win.deleteLater()
    QCoreApplication.sendPostedEvents(None,QEvent.DeferredDelete)
