import Cocoa
import UniformTypeIdentifiers

let repo = URL(fileURLWithPath: "/Users/josue/Documents/iglesia-gethsemani.github.io")

final class AppDelegate: NSObject, NSApplicationDelegate {
    let window = NSWindow(
        contentRect: NSRect(x: 0, y: 0, width: 560, height: 520),
        styleMask: [.titled, .closable, .miniaturizable],
        backing: .buffered,
        defer: false
    )
    let tripticoName = NSTextField(labelWithString: "Sin archivo")
    let cumpleanosName = NSTextField(labelWithString: "Sin archivo")
    let imagenName = NSTextField(labelWithString: "Sin archivo")
    let status = NSTextField(wrappingLabelWithString: "")
    let publishButton = NSButton(title: "Publicar", target: nil, action: nil)
    var triptico: URL?
    var cumpleanos: URL?
    var imagen: URL?
    var cajas: [ClosureBox] = []

    func applicationDidFinishLaunching(_ notification: Notification) {
        NSApp.setActivationPolicy(.regular)
        NSApp.appearance = NSAppearance(named: .aqua)
        armarVentana()
        window.center()
        window.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps: true)
    }

    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool { true }

    private func armarVentana() {
        let claro = NSAppearance(named: .aqua)
        window.appearance = claro
        window.title = "Publicar semana"
        window.backgroundColor = .windowBackgroundColor
        window.contentMinSize = NSSize(width: 520, height: 480)

        let contenido = NSView(frame: window.contentView!.bounds)
        contenido.translatesAutoresizingMaskIntoConstraints = false
        window.contentView = contenido

        let titulo = NSTextField(labelWithString: "Publicar la semana")
        titulo.font = .systemFont(ofSize: 22, weight: .semibold)
        titulo.textColor = .labelColor

        let ayuda = NSTextField(wrappingLabelWithString: "El tríptico es obligatorio. Los cumpleaños y la imagen solo si hay que cambiarlos.")
        ayuda.font = .systemFont(ofSize: 13)
        ayuda.textColor = .secondaryLabelColor
        ayuda.preferredMaxLayoutWidth = 500

        let filaTriptico = fila("Tríptico", "PDF del boletín", tripticoName) { [weak self] in self?.elegirTriptico() }
        let filaCumple = fila("Cumpleaños del mes", "PDF o texto, solo si cambia el mes", cumpleanosName) { [weak self] in self?.elegirCumpleanos() }
        let filaImagen = fila("Imagen de la predicación", "Opcional", imagenName) { [weak self] in self?.elegirImagen() }

        status.stringValue = "Elige el tríptico y pulsa Publicar."
        status.font = .systemFont(ofSize: 13)
        status.textColor = .secondaryLabelColor
        status.preferredMaxLayoutWidth = 500
        status.maximumNumberOfLines = 6

        publishButton.title = "Publicar"
        publishButton.bezelStyle = .rounded
        publishButton.controlSize = .large
        publishButton.font = .systemFont(ofSize: 17, weight: .semibold)
        publishButton.keyEquivalent = "\r"
        publishButton.target = self
        publishButton.action = #selector(publicar)
        publishButton.translatesAutoresizingMaskIntoConstraints = false

        let pila = NSStackView(views: [titulo, ayuda, filaTriptico, filaCumple, filaImagen, status])
        pila.orientation = .vertical
        pila.alignment = .leading
        pila.spacing = 12
        pila.translatesAutoresizingMaskIntoConstraints = false
        pila.setCustomSpacing(6, after: titulo)
        contenido.addSubview(pila)
        contenido.addSubview(publishButton)

        for filaVista in [filaTriptico, filaCumple, filaImagen] {
            filaVista.widthAnchor.constraint(equalTo: pila.widthAnchor).isActive = true
        }
        status.widthAnchor.constraint(equalTo: pila.widthAnchor).isActive = true
        NSLayoutConstraint.activate([
            pila.topAnchor.constraint(equalTo: contenido.topAnchor, constant: 24),
            pila.leadingAnchor.constraint(equalTo: contenido.leadingAnchor, constant: 24),
            pila.trailingAnchor.constraint(equalTo: contenido.trailingAnchor, constant: -24),
            publishButton.topAnchor.constraint(equalTo: pila.bottomAnchor, constant: 20),
            publishButton.leadingAnchor.constraint(equalTo: pila.leadingAnchor),
            publishButton.trailingAnchor.constraint(equalTo: pila.trailingAnchor),
            publishButton.heightAnchor.constraint(equalToConstant: 40),
            publishButton.bottomAnchor.constraint(equalTo: contenido.bottomAnchor, constant: -24),
        ])
    }

    private func fila(_ titulo: String, _ detalle: String, _ nombre: NSTextField, accion: @escaping () -> Void) -> NSView {
        let caja = NSView()
        caja.translatesAutoresizingMaskIntoConstraints = false
        caja.appearance = NSAppearance(named: .aqua)
        caja.layer?.backgroundColor = NSColor.white.cgColor
        caja.layer?.cornerRadius = 10
        caja.layer?.borderWidth = 1
        caja.layer?.borderColor = NSColor(calibratedWhite: 0.86, alpha: 1).cgColor

        let tituloCampo = NSTextField(labelWithString: titulo)
        tituloCampo.font = .systemFont(ofSize: 15, weight: .semibold)
        tituloCampo.textColor = .labelColor
        let detalleCampo = NSTextField(labelWithString: detalle)
        detalleCampo.font = .systemFont(ofSize: 12)
        detalleCampo.textColor = .secondaryLabelColor
        nombre.font = .systemFont(ofSize: 12)
        nombre.textColor = NSColor(calibratedRed: 0.54, green: 0.41, blue: 0.25, alpha: 1)
        nombre.lineBreakMode = .byTruncatingMiddle

        let textos = NSStackView(views: [tituloCampo, detalleCampo, nombre])
        textos.orientation = .vertical
        textos.alignment = .leading
        textos.spacing = 2
        textos.translatesAutoresizingMaskIntoConstraints = false

        let boton = NSButton(title: "Elegir…", target: nil, action: nil)
        boton.bezelStyle = .rounded
        boton.translatesAutoresizingMaskIntoConstraints = false
        let cajaAccion = ClosureBox(accion)
        cajas.append(cajaAccion)
        boton.target = cajaAccion
        boton.action = #selector(ClosureBox.fire)

        caja.addSubview(textos)
        caja.addSubview(boton)
        NSLayoutConstraint.activate([
            caja.heightAnchor.constraint(equalToConstant: 64),
            textos.leadingAnchor.constraint(equalTo: caja.leadingAnchor, constant: 16),
            textos.centerYAnchor.constraint(equalTo: caja.centerYAnchor),
            textos.trailingAnchor.constraint(lessThanOrEqualTo: boton.leadingAnchor, constant: -12),
            boton.trailingAnchor.constraint(equalTo: caja.trailingAnchor, constant: -16),
            boton.centerYAnchor.constraint(equalTo: caja.centerYAnchor),
        ])
        return caja
    }

    private func elegirTriptico() { elegir([.pdf]) { self.triptico = $0; self.tripticoName.stringValue = $0.lastPathComponent } }
    private func elegirCumpleanos() { elegir([.pdf, .plainText]) { self.cumpleanos = $0; self.cumpleanosName.stringValue = $0.lastPathComponent } }
    private func elegirImagen() {
        elegir([.jpeg, .png, .webP]) { self.imagen = $0; self.imagenName.stringValue = $0.lastPathComponent }
    }

    private func elegir(_ tipos: [UTType], alElegir: @escaping (URL) -> Void) {
        let panel = NSOpenPanel()
        panel.canChooseFiles = true
        panel.canChooseDirectories = false
        panel.allowsMultipleSelection = false
        panel.allowedContentTypes = tipos
        panel.beginSheetModal(for: window) { respuesta in
            if respuesta == .OK, let url = panel.url { alElegir(url) }
        }
    }

    @objc private func publicar() {
        guard let triptico else {
            status.stringValue = "Falta el PDF del tríptico. Pulsa Elegir en la primera fila."
            return
        }
        publishButton.isEnabled = false
        publishButton.title = "Publicando…"
        status.stringValue = "Publicando el culto, subiendo la página y actualizando OBS…"
        let cumpleanos = self.cumpleanos
        let imagen = self.imagen
        DispatchQueue.global(qos: .userInitiated).async {
            let texto = self.ejecutar(triptico: triptico, cumpleanos: cumpleanos, imagen: imagen)
            DispatchQueue.main.async {
                self.status.stringValue = texto
                self.publishButton.isEnabled = true
                self.publishButton.title = "Publicar"
            }
        }
    }

    private func ejecutar(triptico: URL, cumpleanos: URL?, imagen: URL?) -> String {
        let python = repo.appendingPathComponent("tmp/semana-venv/bin/python")
        let programa = FileManager.default.isExecutableFile(atPath: python.path)
            ? python
            : URL(fileURLWithPath: "/opt/homebrew/bin/python3")
        let script = repo.appendingPathComponent("scripts/publicar-semana.py")
        guard FileManager.default.fileExists(atPath: script.path) else {
            return "No encuentro el sitio en \(repo.path)"
        }
        var argumentos = [script.path, "--triptico", triptico.path]
        if let cumpleanos { argumentos += ["--cumpleanos", cumpleanos.path] }
        if let imagen { argumentos += ["--imagen", imagen.path] }

        let proceso = Process()
        proceso.executableURL = programa
        proceso.arguments = argumentos
        proceso.currentDirectoryURL = repo
        var entorno = ProcessInfo.processInfo.environment
        let path = entorno["PATH"] ?? ""
        entorno["PATH"] = "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:" + path
        proceso.environment = entorno
        let salida = Pipe()
        proceso.standardOutput = salida
        proceso.standardError = salida
        do {
            try proceso.run()
            proceso.waitUntilExit()
        } catch {
            return "No se pudo iniciar la publicación.\n\(error.localizedDescription)"
        }
        let datos = salida.fileHandleForReading.readDataToEndOfFile()
        let texto = String(data: datos, encoding: .utf8)?.trimmingCharacters(in: .whitespacesAndNewlines) ?? ""
        if proceso.terminationStatus != 0 {
            return texto.isEmpty ? "La publicación terminó con un error." : texto
        }
        return texto.isEmpty ? "Listo." : texto
    }
}

final class ClosureBox: NSObject {
    let accion: () -> Void
    init(_ accion: @escaping () -> Void) { self.accion = accion }
    @objc func fire() { accion() }
}

let app = NSApplication.shared
let delegate = AppDelegate()
app.delegate = delegate
app.run()
