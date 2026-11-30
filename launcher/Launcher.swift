import AppKit
import Foundation

private func appendLog(_ handle: FileHandle?, _ message: String) {
    guard let data = "\(ISO8601DateFormatter().string(from: Date())) \(message)\n".data(using: .utf8) else { return }
    try? handle?.write(contentsOf: data)
}

final class AppDelegate: NSObject, NSApplicationDelegate {
    private var runner: Process?
    private var presence: Process?
    private var logHandle: FileHandle?
    private var terminating = false

    func applicationDidFinishLaunching(_ notification: Notification) {
        let info = Bundle.main.infoDictionary ?? [:]
        let appName = (info["CFBundleDisplayName"] as? String) ?? "NXPotato"
        guard let rootPath = info["NXPotatoProjectRoot"] as? String else {
            fatalAlert(appName, "NXPotatoProjectRoot is missing from Info.plist")
            return
        }
        let root = URL(fileURLWithPath: rootPath, isDirectory: true)
        var profile = (info["NXPotatoDefaultProfile"] as? String) ?? "fps-30"
        if let index = CommandLine.arguments.firstIndex(of: "--profile"),
           CommandLine.arguments.indices.contains(index + 1) {
            profile = CommandLine.arguments[index + 1]
        }
        let valid = profile.range(of: #"^[a-z0-9][a-z0-9-]*$"#, options: .regularExpression) != nil
        let profileURL = root.appendingPathComponent("profiles/\(profile).env")
        let runnerURL = root.appendingPathComponent("scripts/play-profile")
        guard valid, FileManager.default.isReadableFile(atPath: profileURL.path) else {
            fatalAlert(appName, "Unknown performance profile: \(profile)")
            return
        }
        guard FileManager.default.isExecutableFile(atPath: runnerURL.path) else {
            fatalAlert(appName, "Runner is missing: \(runnerURL.path)")
            return
        }

        let logDirectory = root.appendingPathComponent("state/logs", isDirectory: true)
        try? FileManager.default.createDirectory(at: logDirectory, withIntermediateDirectories: true)
        let logURL = logDirectory.appendingPathComponent("launcher.log")
        if !FileManager.default.fileExists(atPath: logURL.path) {
            FileManager.default.createFile(atPath: logURL.path, contents: nil)
        }
        logHandle = try? FileHandle(forWritingTo: logURL)
        _ = try? logHandle?.seekToEnd()
        appendLog(logHandle, "launch profile=\(profile)")

        if CommandLine.arguments.contains("--detect-only") {
            appendLog(logHandle, "detection-only mode; dmhost will not start")
            return
        }
        startOptionalPresence(root: root, profile: profile, appName: appName)

        let process = Process()
        process.executableURL = runnerURL
        process.arguments = [profile]
        process.currentDirectoryURL = root
        process.standardOutput = logHandle
        process.standardError = logHandle
        process.terminationHandler = { [weak self] child in
            appendLog(self?.logHandle, "runner exit=\(child.terminationStatus)")
            DispatchQueue.main.async {
                self?.stopPresence {
                    if self?.terminating == false { NSApp.terminate(nil) }
                }
            }
        }
        do {
            try process.run()
            runner = process
        } catch {
            stopPresence()
            fatalAlert(appName, "Could not start the runner: \(error.localizedDescription)")
        }
    }

    func applicationShouldTerminate(_ sender: NSApplication) -> NSApplication.TerminateReply {
        guard let runner, runner.isRunning else { return .terminateNow }
        terminating = true
        if presence?.isRunning == true { presence?.terminate() }
        runner.terminate()
        DispatchQueue.global().async {
            runner.waitUntilExit()
            self.presence?.waitUntilExit()
            DispatchQueue.main.async { NSApp.reply(toApplicationShouldTerminate: true) }
        }
        return .terminateLater
    }

    private func fatalAlert(_ title: String, _ text: String) {
        let alert = NSAlert()
        alert.messageText = title
        alert.informativeText = text
        alert.alertStyle = .critical
        alert.runModal()
        NSApp.terminate(nil)
    }

    private func startOptionalPresence(root: URL, profile: String, appName: String) {
        let config = root.appendingPathComponent("config/discord.env")
        let helper = root.appendingPathComponent("launcher/bin/discord-presence")
        guard let text = try? String(contentsOf: config, encoding: .utf8),
              FileManager.default.isExecutableFile(atPath: helper.path) else { return }
        var values: [String: String] = [:]
        for raw in text.split(whereSeparator: \.isNewline) {
            let line = raw.trimmingCharacters(in: .whitespaces)
            if line.isEmpty || line.hasPrefix("#") { continue }
            let parts = line.split(separator: "=", maxSplits: 1, omittingEmptySubsequences: false)
            if parts.count == 2 { values[String(parts[0])] = String(parts[1]) }
        }
        guard let applicationID = values["DISCORD_APPLICATION_ID"],
              !applicationID.isEmpty, applicationID.allSatisfy(\.isNumber) else { return }
        let process = Process()
        process.executableURL = helper
        process.arguments = [
            "--application-id", applicationID,
            "--name", values["DISCORD_NAME"] ?? appName,
            "--large-image", values["DISCORD_LARGE_IMAGE_KEY"] ?? "nxpotato",
            "--large-text", values["DISCORD_LARGE_IMAGE_TEXT"] ?? appName,
            "--details", values["DISCORD_DETAILS"] ?? "Optimized through NXPotato",
            "--state", values["DISCORD_STATE"] ?? profile,
            "--profile", profile,
            "--game-pid", String(ProcessInfo.processInfo.processIdentifier),
            "--start", String(Int(Date().timeIntervalSince1970))
        ]
        process.standardOutput = logHandle
        process.standardError = logHandle
        try? process.run()
        presence = process
    }

    private func stopPresence(completion: (() -> Void)? = nil) {
        guard let presence, presence.isRunning else { completion?(); return }
        presence.terminate()
        DispatchQueue.global().async {
            presence.waitUntilExit()
            DispatchQueue.main.async { completion?() }
        }
    }
}

let app = NSApplication.shared
app.setActivationPolicy(.regular)
let delegate = AppDelegate()
app.delegate = delegate
app.run()
