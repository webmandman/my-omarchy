import QtQuick
import QtQuick.Layouts
import QtQuick.Controls as Controls
import QtQuick.Shapes
import Quickshell
import Quickshell.Io
import qs.Commons
import qs.Commons as Commons
import qs.Ui

BarWidget {
  id: root
  moduleName: "webmandman.my-omarchy"
  implicitWidth: button.implicitWidth
  implicitHeight: button.implicitHeight
  property bool popupOpen: false
  property int uncommitted: 0
  property int unpushed: 0
  readonly property int changeCount: uncommitted + unpushed
  readonly property string cli: Quickshell.env("HOME") + "/.local/bin/my-omarchy"
  function updateCount(values) {
    if (Number.isSafeInteger(values.total) && values.total >= 0 && values.total < 10000000 &&
        Number.isSafeInteger(values.ahead) && values.ahead >= 0 && values.ahead < 10000000) {
      uncommitted = values.total
      unpushed = values.ahead
    }
  }

  // Background updates never replace the row or confirmation under the pointer.
  Process {
    command: [root.cli, "changes", "watch"]
    running: true
    stdout: SplitParser { onRead: function(data) { refreshCount.restart() } }
  }
  Timer {
    id: refreshCount
    interval: 300
    running: true
    onTriggered: {
      if (counter.running || runner.running) restart()
      else counter.running = true
    }
  }
  Process {
    id: counter
    command: [root.cli, "changes", "count"]
    stdout: StdioCollector {
      onStreamFinished: {
        if (text.length > 256) return
        try { root.updateCount(JSON.parse(text)) } catch (err) { /* Keep the last good count. */ }
      }
    }
  }
  property var dataSet: ({rows: [], total: 0, ahead: 0})
  property string notice: ""
  property string pending: ""
  property string token: ""
  property string detail: ""
  property string job: ""
  readonly property color ink: Commons.Color.popups.text
  readonly property color accent: Commons.Color.accent

  Commons.Translations { id: strings; directory: Qt.resolvedUrl("i18n") }

  function close() { popupOpen = false; pending = "" }
  function openDiff(key) {
    if (runner.running || !/^(?:[0-9a-f]{40}|[0-9a-f]{64})$/.test(key)) return
    root.close()
    Quickshell.execDetached(["xdg-terminal-exec", "--app-id=org.omarchy.terminal",
                             "--title=My Omarchy · Git", "-e",
                             Quickshell.env("HOME") + "/.local/bin/my-omarchy", "changes", "diff", key])
  }
  function request(op, key) {
    if (runner.running) return
    pending = ""
    notice = ""
    job = op
    runner.command = [Quickshell.env("HOME") + "/.local/bin/my-omarchy", "changes", op].concat(key ? [key] : [])
    runner.running = true
  }
  function ask(op, key, name) {
    token = key
    detail = name
    pending = op
  }
  function receive(output) {
    job = ""
    try {
      if (output.length > 1024000) throw new Error()
      const parsed = JSON.parse(output)
      if (!Array.isArray(parsed.rows) || parsed.rows.length > 200 || (parsed.commits || []).length > 200) {
        notice = parsed.error === "busy" ? "busy" : "error"
        dataSet = {rows: [], total: 0, ahead: 0}
        return
      }
      root.updateCount(parsed)
      dataSet = parsed
      notice = parsed.notice || parsed.blocked || (parsed.total > 200 || parsed.ahead > 200 ? "limit" : "")
    } catch (err) {
      dataSet = {rows: [], total: 0, ahead: 0}
      notice = "error"
    }
  }

  Process {
    id: runner
    stdout: StdioCollector { onStreamFinished: root.receive(text) }
    onExited: (code, status) => {
      if (code !== 0) root.receive("")
    }
  }

  WidgetButton {
    id: button
    bar: root.bar
    anchors.fill: parent
    hasVisualContent: true
    labelVisible: false
    fixedWidth: root.vertical ? barSize : Style.bar.iconSlot + (number.visible ? number.implicitWidth + Style.space(4) : 0)
    fixedHeight: root.vertical ? Style.bar.iconSlot + (number.visible ? number.implicitHeight : 0) : barSize

    Grid {
      anchors.centerIn: parent
      columns: root.vertical ? 1 : 2
      spacing: root.vertical ? 0 : Style.space(4)
      horizontalItemAlignment: Grid.AlignHCenter
      verticalItemAlignment: Grid.AlignVCenter
      scale: button.pressScale

      // My Omarchy monogram. A diamond floats in the notch between the peaks.
      Item {
        id: mark
        width: Math.round(Style.bar.iconSize * 1.25)
        height: width
        Shape {
          width: 20
          height: 20
          transformOrigin: Item.TopLeft
          scale: mark.width / 20
          preferredRendererType: Shape.CurveRenderer
          ShapePath {
            strokeWidth: -1
            fillColor: button.foreground
            PathSvg { path: "M0 18 L3 3 L10 11 L17 3 L20 18 H16 L14.8 10.5 L10 16.5 L5.2 10.5 L4 18 Z M10 0 L13 3 L10 6 L7 3 Z" }
          }
        }
      }
      Text {
        id: number
        visible: root.changeCount > 0
        textFormat: Text.PlainText
        text: Commons.I18n.formatNumber(root.changeCount)
        color: button.foreground
        font.family: button.fontFamily
        font.pixelSize: button.fontSize
      }
    }
    tooltipText: strings.t("tooltip") + "\n" + strings.t("breakdown")
      .arg(Commons.I18n.formatNumber(root.uncommitted)).arg(Commons.I18n.formatNumber(root.unpushed))
    onPressed: {
      if (root.popupOpen) root.close()
      else {
        root.popupOpen = true
        root.request("list", "")
      }
    }
  }

  component LabelText: Text {
    textFormat: Text.PlainText
    font.family: Style.font.family
    font.pixelSize: Style.font.body
    color: root.ink
    elide: Text.ElideRight
  }
  component ChangeLink: Rectangle {
    id: link
    required property string title
    required property string subtitle
    required property string key
    Layout.fillWidth: true
    Layout.fillHeight: true
    Layout.minimumWidth: 0
    radius: Style.space(5)
    color: hover.hovered ? Qt.alpha(root.ink, 0.08) : "transparent"
    HoverHandler { id: hover; cursorShape: Qt.PointingHandCursor }
    TapHandler { onTapped: root.openDiff(link.key) }
    Column {
      anchors.verticalCenter: parent.verticalCenter
      x: Style.space(4)
      width: Math.max(0, parent.width - Style.space(27))
      spacing: Style.space(3)
      LabelText { width: parent.width; text: link.title; font.bold: true }
      LabelText { width: parent.width; text: link.subtitle; opacity: 0.7 }
    }
    LabelText {
      anchors.right: parent.right
      anchors.rightMargin: Style.space(6)
      anchors.verticalCenter: parent.verticalCenter
      text: "›"
      font.pixelSize: Style.font.subtitle
      color: root.accent
    }
  }
  component Action: Rectangle {
    id: action
    required property string caption
    property bool primary: false
    signal chosen()
    implicitWidth: label.implicitWidth + Style.space(18)
    implicitHeight: Style.space(30)
    radius: Style.space(5)
    enabled: !runner.running
    opacity: enabled ? 1 : 0.45
    color: primary ? root.accent : Qt.alpha(root.ink, mouse.containsMouse ? 0.18 : 0.07)
    LabelText {
      id: label
      anchors.centerIn: parent
      text: action.caption
      color: action.primary ? Commons.Color.background : root.ink
      font.bold: action.primary
    }
    MouseArea {
      id: mouse
      anchors.fill: parent
      hoverEnabled: true
      cursorShape: Qt.PointingHandCursor
      onClicked: action.chosen()
    }
  }

  component ChangeList: ListView {
    id: view
    required property int rowHeight
    readonly property bool overflowing: count * rowHeight > height + 0.5
    readonly property real rowWidth: width - (overflowing ? Style.space(15) : 0)
    visible: count > 0
    Layout.fillWidth: true
    Layout.fillHeight: true
    Layout.minimumHeight: Math.min(count, 1) * rowHeight
    Layout.preferredHeight: count * rowHeight
    Layout.maximumHeight: count * rowHeight
    clip: true
    boundsBehavior: Flickable.StopAtBounds
    Controls.ScrollBar.vertical: Controls.ScrollBar {
      id: scroll
      policy: view.overflowing ? Controls.ScrollBar.AlwaysOn : Controls.ScrollBar.AlwaysOff
      interactive: true
      hoverEnabled: true
      implicitWidth: Style.space(8)
      padding: 0
      minimumSize: Math.min(1, Style.space(24) / Math.max(1, height))
      background: Rectangle {
        color: Qt.alpha(root.ink, 0.12)
        radius: width / 2
      }
      contentItem: Rectangle {
        implicitWidth: Style.space(8)
        radius: width / 2
        color: Qt.alpha(root.ink, scroll.pressed || scroll.hovered ? 0.95 : 0.58)
      }
    }
  }

  PopupCard {
    id: popup
    anchorItem: root
    bar: root.bar
    owner: root
    open: root.popupOpen
    contentWidth: popup.fittedContentWidth(Style.space(485))
    contentHeight: popup.fittedContentHeight(column.implicitHeight, Math.max(120, popup.screenH - 100))
    ColumnLayout {
      id: column
      anchors.fill: parent
      spacing: Style.space(10)
      RowLayout {
        Layout.fillWidth: true
        LabelText {
          text: strings.t("changes")
          font.pixelSize: Style.font.subtitle
          font.bold: true
          Layout.fillWidth: true
        }
        Action { caption: strings.t("refresh"); onChosen: root.request("list", "") }
      }
      Rectangle { Layout.fillWidth: true; implicitHeight: 1; color: Qt.alpha(root.ink, 0.15) }
      LabelText {
        visible: !runner.running && root.dataSet.total === 0 && !root.notice
        text: strings.t("clean")
        Layout.fillWidth: true
        horizontalAlignment: Text.AlignHCenter
        padding: Style.space(10)
        opacity: 0.75
      }
      ChangeList {
        id: list
        rowHeight: Style.space(59)
        model: root.dataSet.rows
        delegate: RowLayout {
          id: row
          required property var modelData
          width: list.rowWidth
          height: list.rowHeight
          spacing: Style.space(7)
          ChangeLink {
            title: row.modelData.label
            key: row.modelData.token
            subtitle: [strings.t(row.modelData.kind), strings.tn("files",row.modelData.count).arg(Commons.I18n.formatNumber(row.modelData.count)),
                       row.modelData.path === row.modelData.label ? "" : row.modelData.path].filter(Boolean).join(" · ")
          }
          LabelText { visible: row.modelData.locked; text: strings.t("locked") }
          Action {
            visible: !row.modelData.locked
            caption: strings.t("undo")
            onChosen: root.ask("undo", row.modelData.token, row.modelData.label)
          }
          Action {
            visible: !row.modelData.locked && !root.dataSet.blocked
            primary: true
            caption: strings.t("save")
            onChosen: {
              if (root.dataSet.ahead) root.ask("save", row.modelData.token, row.modelData.label)
              else root.request("save", row.modelData.token)
            }
          }
        }
      }
      Rectangle { visible: root.dataSet.ahead > 0; Layout.fillWidth: true; implicitHeight: 1; color: Qt.alpha(root.ink, 0.15) }
      RowLayout {
        visible: root.dataSet.ahead > 0
        Layout.fillWidth: true
        LabelText {
          Layout.fillWidth: true
          text: strings.tn("ahead",root.dataSet.ahead).arg(Commons.I18n.formatNumber(root.dataSet.ahead))
          color: root.accent
        }
        Action {
          visible: !root.dataSet.blocked
          caption: strings.t("push")
          onChosen: root.ask("push", root.dataSet.stamp, "")
        }
      }
      ChangeList {
        id: commits
        rowHeight: Style.space(54)
        model: root.dataSet.commits || []
        delegate: RowLayout {
          required property var modelData
          id: commitRow
          width: commits.rowWidth
          height: commits.rowHeight
          ChangeLink {
            title: commitRow.modelData.label
            subtitle: commitRow.modelData.id.slice(0, 10)
            key: commitRow.modelData.id
          }
        }
      }
      LabelText {
        visible: text.length > 0
        Layout.fillWidth: true
        wrapMode: Text.Wrap
        elide: Text.ElideNone
        opacity: 0.85
        text: root.pending ? strings.t(root.pending === "undo" ? "askUndo" : root.pending === "push" ? "askPush" : "askSave").arg(root.detail)
            : root.job ? strings.t(root.job === "list" ? "loading" : "working")
            : root.notice ? strings.t(root.notice) : root.dataSet.total ? strings.t("hint") : ""
      }
      RowLayout {
        Layout.alignment: Qt.AlignRight
        visible: root.pending !== ""
        Action { caption: strings.t("cancel"); onChosen: root.pending = "" }
        Action { caption: strings.t("confirm"); primary: true; onChosen: root.request(root.pending, root.token) }
      }
    }
  }
}
