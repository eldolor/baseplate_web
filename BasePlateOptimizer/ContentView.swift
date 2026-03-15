import SwiftUI

// MARK: - Theme Colors

struct AppTheme {
    static let headerGradient = LinearGradient(
        colors: [Color(red: 0.1, green: 0.1, blue: 0.18),
                 Color(red: 0.086, green: 0.13, blue: 0.24),
                 Color(red: 0.059, green: 0.2, blue: 0.376)],
        startPoint: .topLeading,
        endPoint: .bottomTrailing
    )
    static let accent = Color(red: 0.059, green: 0.2, blue: 0.376)
    static let cardBackground = Color(.systemGray6)
}

// MARK: - Main Content View

struct ContentView: View {
    @StateObject private var viewModel = OptimizerViewModel()
    @State private var showEducation = false
    @State private var showGlossary = false

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(spacing: 20) {
                    headerCard
                    plateDimensionsSection
                    columnSection
                    boltPatternSection
                    loadingSection
                    optimizationParamsSection
                    setupPreview
                    configSummary
                    optimizeButton
                    resultsSection
                    educationSection
                }
                .padding(.horizontal)
                .padding(.bottom, 40)
            }
            .background(Color(.systemGroupedBackground))
            .navigationTitle("Optimizer")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .topBarTrailing) {
                    Menu {
                        Button { showEducation.toggle() } label: {
                            Label("What is a Base Plate?", systemImage: "questionmark.circle")
                        }
                        Button { showGlossary.toggle() } label: {
                            Label("Glossary", systemImage: "book")
                        }
                    } label: {
                        Image(systemName: "info.circle")
                    }
                }
            }
            .sheet(isPresented: $showEducation) { EducationSheet() }
            .sheet(isPresented: $showGlossary) { GlossarySheet() }
            .sheet(isPresented: $viewModel.showShareSheet) {
                if let image = viewModel.resultImage {
                    ShareSheet(items: [image])
                }
            }
            .sheet(isPresented: $viewModel.showDXFShareSheet) {
                if let url = viewModel.dxfFileURL {
                    ShareSheet(items: [url])
                }
            }
        }
    }

    // MARK: - Header

    private var headerCard: some View {
        VStack(alignment: .leading, spacing: 6) {
            HStack {
                Image(systemName: "wrench.and.screwdriver.fill")
                    .font(.title2)
                Text("Base Plate Topology Optimizer")
                    .font(.title3.bold())
            }
            Text("Design lighter, stronger steel base plates using topology optimization.")
                .font(.subheadline)
                .opacity(0.9)
            Text("Set your dimensions, hit optimize, and download the result.")
                .font(.caption)
                .opacity(0.7)
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding()
        .foregroundStyle(.white)
        .background(AppTheme.headerGradient)
        .clipShape(RoundedRectangle(cornerRadius: 14))
    }

    // MARK: - Plate Dimensions

    private var plateDimensionsSection: some View {
        SectionCard(title: "Plate Dimensions", icon: "rectangle") {
            Picker("Plate Shape", selection: $viewModel.plateShape) {
                ForEach(PlateShape.allCases) { shape in
                    Text(shape.rawValue).tag(shape)
                }
            }
            .pickerStyle(.segmented)

            if viewModel.plateShape == .square {
                ParamSlider(title: "Side Length", value: $viewModel.plateSide,
                            range: 100...800, step: 10, unit: "mm")
            } else {
                ParamSlider(title: "Width", value: $viewModel.plateWidth,
                            range: 100...1000, step: 10, unit: "mm")
                ParamSlider(title: "Height", value: $viewModel.plateHeight,
                            range: 100...1000, step: 10, unit: "mm")
            }

            ParamSlider(title: "Thickness", value: $viewModel.plateThickness,
                        range: 10...80, step: 1, unit: "mm")
        }
    }

    // MARK: - Column

    private var columnSection: some View {
        SectionCard(title: "Column", icon: "square.dashed") {
            Picker("Column Type", selection: $viewModel.columnType) {
                ForEach(ColumnType.allCases) { type in
                    Text(type.rawValue).tag(type)
                }
            }
            .pickerStyle(.segmented)

            ParamSlider(title: "Column Size", value: $viewModel.columnSize,
                        range: 50...min(viewModel.effectivePlateWidth * 0.8, 600),
                        step: 10, unit: "mm")
        }
    }

    // MARK: - Bolt Pattern

    private var boltPatternSection: some View {
        SectionCard(title: "Bolt Pattern", icon: "circle.grid.cross") {
            Picker("Pattern", selection: $viewModel.boltPattern) {
                ForEach(BoltPattern.allCases) { pattern in
                    Text(pattern.rawValue).tag(pattern)
                }
            }
            .pickerStyle(.segmented)

            HStack {
                Text("Bolts: \(viewModel.boltPattern.boltCount)")
                    .font(.caption)
                    .foregroundStyle(.secondary)
                Spacer()
                Text("Edge distance: \(viewModel.edgeDistance, specifier: "%.0f") mm")
                    .font(.caption)
                    .foregroundStyle(.secondary)
            }

            ParamSlider(title: "Bolt Diameter", value: $viewModel.boltDia,
                        range: 12...36, step: 2, unit: "mm")
        }
    }

    // MARK: - Loading

    private var loadingSection: some View {
        SectionCard(title: "Loading", icon: "arrow.down.circle") {
            Picker("Load Type", selection: $viewModel.loadingType) {
                ForEach(LoadingType.allCases) { type in
                    Text(type.label).tag(type)
                }
            }
            .pickerStyle(.segmented)

            ParamSlider(title: "Vertical Load", value: $viewModel.appliedLoad,
                        range: 10...1000, step: 10, unit: "kN")

            Text("\(viewModel.appliedLoad * 0.2248, specifier: "%.0f") lbs")
                .font(.caption2)
                .foregroundStyle(.secondary)
        }
    }

    // MARK: - Optimization Parameters

    private var optimizationParamsSection: some View {
        SectionCard(title: "Optimization", icon: "slider.horizontal.3") {
            ParamSlider(title: "Volume Fraction", value: $viewModel.volfrac,
                        range: 0.1...0.8, step: 0.05, unit: "",
                        format: "%.2f")
            Text("Keep \(viewModel.volfrac * 100, specifier: "%.0f")% of material, remove \((1 - viewModel.volfrac) * 100, specifier: "%.0f")%")
                .font(.caption2)
                .foregroundStyle(.secondary)

            ParamSlider(title: "Penalty", value: $viewModel.penal,
                        range: 1.0...5.0, step: 0.5, unit: "",
                        format: "%.1f")

            ParamSlider(title: "Filter Radius", value: $viewModel.rmin,
                        range: 1.0...10.0, step: 0.5, unit: "",
                        format: "%.1f")
        }
    }

    // MARK: - Setup Preview

    private var setupPreview: some View {
        SectionCard(title: "Setup Preview", icon: "eye") {
            SetupPreviewCanvas(viewModel: viewModel)
                .frame(height: 250)
                .clipShape(RoundedRectangle(cornerRadius: 8))
        }
    }

    // MARK: - Configuration Summary

    private var configSummary: some View {
        SectionCard(title: "Configuration Summary", icon: "list.bullet.clipboard") {
            VStack(spacing: 8) {
                SummaryRow(label: "Plate", value: String(format: "%.0f × %.0f × %.0f mm", viewModel.effectivePlateWidth, viewModel.effectivePlateHeight, viewModel.plateThickness))
                SummaryRow(label: "Column", value: "\(viewModel.columnType.rawValue), \(String(format: "%.0f", viewModel.columnSize)) mm")
                SummaryRow(label: "Bolts", value: "\(viewModel.boltPattern.boltCount) (\(viewModel.boltPattern.rawValue))")
                SummaryRow(label: "Load", value: String(format: "%.0f kN", viewModel.appliedLoad))
                SummaryRow(label: "Volume Target", value: String(format: "%.0f%%", viewModel.volfrac * 100))
            }
        }
    }

    // MARK: - Optimize Button

    private var optimizeButton: some View {
        Button(action: { viewModel.runOptimization() }) {
            HStack(spacing: 10) {
                if viewModel.isOptimizing {
                    ProgressView()
                        .progressViewStyle(CircularProgressViewStyle(tint: .white))
                        .scaleEffect(0.8)
                } else {
                    Image(systemName: "gearshape.fill")
                }
                Text(viewModel.isOptimizing ? "Optimizing..." : "Run Optimization")
                    .fontWeight(.semibold)
            }
            .frame(maxWidth: .infinity)
            .padding(.vertical, 16)
            .background(
                viewModel.isOptimizing
                    ? Color.gray
                    : AppTheme.accent
            )
            .foregroundColor(.white)
            .clipShape(RoundedRectangle(cornerRadius: 12))
        }
        .disabled(viewModel.isOptimizing)
    }

    // MARK: - Results Section

    @ViewBuilder
    private var resultsSection: some View {
        if viewModel.optimizationComplete || viewModel.hasError || viewModel.isOptimizing {
            SectionCard(title: "Results", icon: "chart.bar.fill") {
                // Status message
                if !viewModel.statusMessage.isEmpty {
                    HStack {
                        Image(systemName: viewModel.hasError ? "exclamationmark.triangle.fill" : (viewModel.isOptimizing ? "hourglass" : "checkmark.circle.fill"))
                            .foregroundStyle(viewModel.hasError ? .red : (viewModel.isOptimizing ? .orange : .green))
                        Text(viewModel.statusMessage)
                            .font(.subheadline)
                            .foregroundStyle(viewModel.hasError ? .red : .primary)
                    }
                    .padding(12)
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .background(
                        viewModel.hasError
                            ? Color.red.opacity(0.1)
                            : (viewModel.isOptimizing ? Color.orange.opacity(0.1) : Color.green.opacity(0.1))
                    )
                    .clipShape(RoundedRectangle(cornerRadius: 8))
                }

                // Result image
                if let resultImage = viewModel.resultImage {
                    Image(uiImage: resultImage)
                        .resizable()
                        .scaledToFit()
                        .frame(maxWidth: .infinity)
                        .clipShape(RoundedRectangle(cornerRadius: 8))
                        .shadow(radius: 2)

                    Button(action: { viewModel.shareResults() }) {
                        Label("Share Image", systemImage: "square.and.arrow.up")
                            .frame(maxWidth: .infinity)
                            .padding(.vertical, 12)
                    }
                    .buttonStyle(.bordered)

                    if viewModel.dxfData != nil {
                        Button(action: { viewModel.exportDXF() }) {
                            Label("Export DXF", systemImage: "doc.badge.arrow.up")
                                .frame(maxWidth: .infinity)
                                .padding(.vertical, 12)
                        }
                        .buttonStyle(.bordered)
                        .tint(.orange)
                    }
                }
            }
        }
    }

    // MARK: - Education Quick Info

    private var educationSection: some View {
        DisclosureGroup {
            VStack(alignment: .leading, spacing: 12) {
                Text("A **base plate** is a flat steel plate welded to the bottom of a steel column. It spreads the column's load over a larger area of the concrete foundation and is fastened down with **anchor bolts**.")
                    .font(.subheadline)

                Text("This tool finds the optimal shape — it removes material where it isn't needed, giving you a lighter plate that's still strong enough.")
                    .font(.subheadline)

                Label("Structural Engineers", systemImage: "building.2")
                Label("Engineering Students", systemImage: "graduationcap")
                Label("Steel Fabricators", systemImage: "hammer")
                Label("Makers & DIY Builders", systemImage: "wrench")
            }
            .font(.caption)
            .padding(.top, 8)
        } label: {
            Label("What is a Base Plate?", systemImage: "questionmark.circle")
                .font(.subheadline.bold())
        }
        .padding()
        .background(AppTheme.cardBackground)
        .clipShape(RoundedRectangle(cornerRadius: 12))
    }
}

// MARK: - Setup Preview Canvas

struct SetupPreviewCanvas: View {
    @ObservedObject var viewModel: OptimizerViewModel

    var body: some View {
        GeometryReader { geo in
            let pw = viewModel.effectivePlateWidth
            let ph = viewModel.effectivePlateHeight
            let scale = min((geo.size.width - 40) / pw, (geo.size.height - 40) / ph)
            let offsetX = (geo.size.width - pw * scale) / 2
            let offsetY = (geo.size.height - ph * scale) / 2

            ZStack {
                Color(white: 0.94)

                Canvas { context, _ in
                    // Plate outline
                    let plateRect = CGRect(x: offsetX, y: offsetY,
                                           width: pw * scale, height: ph * scale)
                    let platePath = Path(roundedRect: plateRect, cornerRadius: 2)
                    context.fill(platePath, with: .color(Color(.systemGray4)))
                    context.stroke(platePath, with: .color(.primary), lineWidth: 2)

                    // Column footprint
                    let cf = viewModel.columnFootprint
                    let colRect = CGRect(x: offsetX + cf.origin.x * scale,
                                         y: offsetY + cf.origin.y * scale,
                                         width: cf.width * scale,
                                         height: cf.height * scale)

                    if viewModel.columnType == .round {
                        let r = min(colRect.width, colRect.height) / 2
                        let center = CGPoint(x: colRect.midX, y: colRect.midY)
                        let circlePath = Path(ellipseIn: CGRect(x: center.x - r, y: center.y - r,
                                                                 width: r * 2, height: r * 2))
                        context.fill(circlePath, with: .color(Color.blue.opacity(0.2)))
                        context.stroke(circlePath, with: .color(.blue), style: StrokeStyle(lineWidth: 2, dash: [6, 4]))
                    } else {
                        let colPath = Path(roundedRect: colRect, cornerRadius: 1)
                        context.fill(colPath, with: .color(Color.blue.opacity(0.2)))
                        context.stroke(colPath, with: .color(.blue), style: StrokeStyle(lineWidth: 2, dash: [6, 4]))
                    }

                    // Bolts
                    let boltR: CGFloat = max(6, viewModel.boltDia * scale / 2)
                    for bolt in viewModel.boltPositions {
                        let cx = offsetX + bolt.x * scale
                        let cy = offsetY + bolt.y * scale
                        let boltPath = Path(ellipseIn: CGRect(x: cx - boltR, y: cy - boltR,
                                                               width: boltR * 2, height: boltR * 2))
                        context.fill(boltPath, with: .color(Color.red))
                        context.stroke(boltPath, with: .color(Color(red: 0.8, green: 0, blue: 0)), lineWidth: 2)
                    }
                }

                // Labels overlay
                VStack {
                    HStack {
                        Spacer()
                        VStack(alignment: .trailing, spacing: 2) {
                            HStack(spacing: 4) {
                                Circle().fill(.red).frame(width: 8, height: 8)
                                Text("Bolts (\(viewModel.boltPattern.boltCount))")
                            }
                            HStack(spacing: 4) {
                                RoundedRectangle(cornerRadius: 1)
                                    .stroke(.blue, style: StrokeStyle(lineWidth: 1.5, dash: [3, 2]))
                                    .frame(width: 12, height: 8)
                                Text("Column")
                            }
                        }
                        .font(.caption2)
                        .padding(8)
                        .background(.ultraThinMaterial)
                        .clipShape(RoundedRectangle(cornerRadius: 6))
                    }
                    Spacer()
                    Text("\(viewModel.effectivePlateWidth, specifier: "%.0f") × \(viewModel.effectivePlateHeight, specifier: "%.0f") mm")
                        .font(.caption.bold())
                        .padding(6)
                        .background(.ultraThinMaterial)
                        .clipShape(RoundedRectangle(cornerRadius: 6))
                }
                .padding(8)
            }
        }
    }
}

// MARK: - Reusable Components

struct SectionCard<Content: View>: View {
    let title: String
    let icon: String
    @ViewBuilder let content: Content

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            Label(title, systemImage: icon)
                .font(.subheadline.bold())
                .foregroundStyle(AppTheme.accent)
            content
        }
        .padding()
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(AppTheme.cardBackground)
        .clipShape(RoundedRectangle(cornerRadius: 12))
    }
}

struct ParamSlider: View {
    let title: String
    @Binding var value: Double
    let range: ClosedRange<Double>
    var step: Double = 1
    var unit: String = ""
    var format: String = "%.0f"

    var body: some View {
        VStack(alignment: .leading, spacing: 4) {
            HStack {
                Text(title)
                    .font(.subheadline)
                Spacer()
                Text("\(value, specifier: format)\(unit.isEmpty ? "" : " \(unit)")")
                    .font(.subheadline)
                    .foregroundStyle(.secondary)
                    .monospacedDigit()
            }
            Slider(value: $value, in: range, step: step)
                .tint(AppTheme.accent)
        }
    }
}

struct SummaryRow: View {
    let label: String
    let value: String

    var body: some View {
        HStack {
            Text(label)
                .font(.caption)
                .foregroundStyle(.secondary)
            Spacer()
            Text(value)
                .font(.caption.bold())
        }
    }
}

// MARK: - Share Sheet

struct ShareSheet: UIViewControllerRepresentable {
    let items: [Any]

    func makeUIViewController(context: Context) -> UIActivityViewController {
        UIActivityViewController(activityItems: items, applicationActivities: nil)
    }

    func updateUIViewController(_ uiViewController: UIActivityViewController, context: Context) {}
}

// MARK: - Education Sheet

struct EducationSheet: View {
    @Environment(\.dismiss) private var dismiss

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: 20) {
                    VStack(alignment: .leading, spacing: 8) {
                        Text("What is a Base Plate?")
                            .font(.title2.bold())
                        Text("A flat steel plate welded to the bottom of a steel column. It spreads the column's load over a larger area of the concrete foundation and is fastened down with anchor bolts.")
                    }

                    VStack(alignment: .leading, spacing: 8) {
                        Text("How This Tool Works")
                            .font(.headline)
                        Text("Topology optimization finds the best material layout — it keeps material where structural loads demand it and removes material everywhere else. The result is a lighter plate that still transfers loads safely.")
                    }

                    VStack(alignment: .leading, spacing: 8) {
                        Text("How to Use")
                            .font(.headline)
                        StepView(number: 1, text: "Set plate dimensions (mm)")
                        StepView(number: 2, text: "Define your column shape and size")
                        StepView(number: 3, text: "Choose bolt pattern")
                        StepView(number: 4, text: "Enter the vertical load (kN)")
                        StepView(number: 5, text: "Set volume fraction (how much material to keep)")
                        StepView(number: 6, text: "Tap Run Optimization")
                        StepView(number: 7, text: "View, share, or export the optimized design")
                    }

                    VStack(alignment: .leading, spacing: 8) {
                        Text("Who Is This For?")
                            .font(.headline)
                        UsePill(icon: "building.2", text: "Structural Engineers")
                        UsePill(icon: "graduationcap", text: "Engineering Students")
                        UsePill(icon: "hammer", text: "Steel Fabricators")
                        UsePill(icon: "wrench", text: "Makers & DIY Builders")
                        UsePill(icon: "pencil.and.ruler", text: "Architects")
                    }

                    VStack(alignment: .leading, spacing: 8) {
                        Text("Real-World Uses")
                            .font(.headline)
                        BulletPoint("Column-to-foundation connections in buildings")
                        BulletPoint("Steel canopies & carport post base plates")
                        BulletPoint("Equipment mount pedestals bolted to floor")
                        BulletPoint("Sign poles & mast base attachments")
                        BulletPoint("Handrail post mounting plates")
                    }
                }
                .padding()
            }
            .navigationTitle("Learn")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .topBarTrailing) {
                    Button("Done") { dismiss() }
                }
            }
        }
    }
}

struct StepView: View {
    let number: Int
    let text: String
    var body: some View {
        HStack(alignment: .top, spacing: 10) {
            Text("\(number)")
                .font(.caption.bold())
                .foregroundStyle(.white)
                .frame(width: 24, height: 24)
                .background(AppTheme.accent)
                .clipShape(Circle())
            Text(text)
                .font(.subheadline)
        }
    }
}

struct UsePill: View {
    let icon: String
    let text: String
    var body: some View {
        Label(text, systemImage: icon)
            .font(.subheadline)
            .padding(.horizontal, 12)
            .padding(.vertical, 6)
            .background(Color.blue.opacity(0.1))
            .clipShape(Capsule())
    }
}

struct BulletPoint: View {
    let text: String
    init(_ text: String) { self.text = text }
    var body: some View {
        HStack(alignment: .top, spacing: 8) {
            Text("•").font(.subheadline).foregroundStyle(.secondary)
            Text(text).font(.subheadline)
        }
    }
}

// MARK: - Glossary Sheet

struct GlossarySheet: View {
    @Environment(\.dismiss) private var dismiss

    private let terms: [(String, String)] = [
        ("Base Plate", "A flat steel plate welded to the bottom of a column to spread load onto the foundation."),
        ("Anchor Bolt", "A bolt embedded in concrete that holds the base plate down."),
        ("Topology Optimization", "A computer method that finds the best material layout — keeps material where needed, removes where not."),
        ("SIMP Method", "\"Solid Isotropic Material with Penalization\" — the algorithm used here. Industry standard."),
        ("Volume Fraction", "Target percentage of material to keep (e.g., 0.4 = keep 40%)."),
        ("Compliance", "A measure of structural flexibility. Lower compliance = stiffer/stronger design."),
        ("kN", "Kilonewton — unit of force. 1 kN ≈ 225 lbs ≈ 102 kg."),
        ("DXF", "Drawing Exchange Format — opens in AutoCAD, SolidWorks, Fusion 360."),
        ("SVG", "Scalable Vector Graphics — opens in Tinkercad, Inkscape, browsers, laser cutters.")
    ]

    var body: some View {
        NavigationStack {
            List(terms, id: \.0) { term, definition in
                VStack(alignment: .leading, spacing: 4) {
                    Text(term).font(.subheadline.bold())
                    Text(definition).font(.caption).foregroundStyle(.secondary)
                }
                .padding(.vertical, 4)
            }
            .navigationTitle("Glossary")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .topBarTrailing) {
                    Button("Done") { dismiss() }
                }
            }
        }
    }
}

// MARK: - Previews

struct ContentView_Previews: PreviewProvider {
    static var previews: some View {
        ContentView()
    }
}
