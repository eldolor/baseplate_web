import SwiftUI
import Foundation
import UIKit
import Combine

// MARK: - Data Models

struct OptimizationRequest: Codable {
    let plate_length: Double
    let plate_width: Double
    let column_size: Double
    let column_type: String
    let bolt_rows: Int
    let bolt_cols: Int
    let bolt_dia: Double
    let bolt_spacing_x: Double
    let bolt_spacing_y: Double
    let loading_type: String
    let applied_load: Double
    let volfrac: Double
    let penal: Double
    let rmin: Double
}

struct OptimizationResponse: Codable {
    let success: Bool
    let message: String
    let png_base64: String?
    let dxf_base64: String?
    let svg_data: String?
}

// MARK: - Enums

enum PlateShape: String, CaseIterable, Identifiable {
    case square = "Square"
    case rectangular = "Rectangular"
    var id: String { rawValue }
}

enum ColumnType: String, CaseIterable, Identifiable {
    case square = "Square"
    case round = "Round"
    var id: String { rawValue }
}

enum LoadingType: String, CaseIterable, Identifiable {
    case uniform = "Uniform distributed load"
    case point = "Point load"
    var id: String { rawValue }
    var label: String {
        switch self {
        case .uniform: return "Uniform"
        case .point: return "Point"
        }
    }
}

enum BoltPattern: String, CaseIterable, Identifiable {
    case fourCorner = "4-corner"
    case fourWide = "4-wide"
    case sixBolt = "6-bolt"
    case eightBolt = "8-bolt"
    var id: String { rawValue }
    var boltCount: Int {
        switch self {
        case .fourCorner, .fourWide: return 4
        case .sixBolt: return 6
        case .eightBolt: return 8
        }
    }
}

// MARK: - Bolt Position

struct BoltPosition: Identifiable {
    let id = UUID()
    let x: Double
    let y: Double
}

// MARK: - ViewModel

class OptimizerViewModel: ObservableObject {
    // API Configuration
    private let apiBaseURL = "https://vjr5prxnqvg7klw3nkidd346vy0xerqc.lambda-url.us-east-1.on.aws"

    // Plate Dimensions
    @Published var plateShape: PlateShape = .square
    @Published var plateSide: Double = 400
    @Published var plateWidth: Double = 400
    @Published var plateHeight: Double = 300
    @Published var plateThickness: Double = 25

    // Column Settings
    @Published var columnType: ColumnType = .square
    @Published var columnSize: Double = 150

    // Bolt Pattern
    @Published var boltPattern: BoltPattern = .fourCorner
    @Published var boltDia: Double = 22

    // Loading
    @Published var loadingType: LoadingType = .uniform
    @Published var appliedLoad: Double = 200

    // Optimization Parameters
    @Published var volfrac: Double = 0.4
    @Published var penal: Double = 3.0
    @Published var rmin: Double = 3.0

    // Results
    @Published var isOptimizing: Bool = false
    @Published var resultImage: UIImage?
    @Published var dxfData: Data?
    @Published var statusMessage: String = ""
    @Published var hasError: Bool = false
    @Published var showShareSheet: Bool = false
    @Published var showDXFShareSheet: Bool = false
    @Published var optimizationComplete: Bool = false

    // Computed properties
    var effectivePlateWidth: Double {
        plateShape == .square ? plateSide : plateWidth
    }

    var effectivePlateHeight: Double {
        plateShape == .square ? plateSide : plateHeight
    }

    var edgeDistance: Double {
        0.15 * min(effectivePlateWidth, effectivePlateHeight)
    }

    var boltPositions: [BoltPosition] {
        let w = effectivePlateWidth
        let h = effectivePlateHeight
        let ex = edgeDistance
        let ey = edgeDistance

        switch boltPattern {
        case .fourCorner:
            return [
                BoltPosition(x: ex, y: ey),
                BoltPosition(x: w - ex, y: ey),
                BoltPosition(x: ex, y: h - ey),
                BoltPosition(x: w - ex, y: h - ey)
            ]
        case .fourWide:
            return [
                BoltPosition(x: ex, y: h / 2 - ey),
                BoltPosition(x: ex, y: h / 2 + ey),
                BoltPosition(x: w - ex, y: h / 2 - ey),
                BoltPosition(x: w - ex, y: h / 2 + ey)
            ]
        case .sixBolt:
            return [
                BoltPosition(x: ex, y: ey),
                BoltPosition(x: w / 2, y: ey),
                BoltPosition(x: w - ex, y: ey),
                BoltPosition(x: ex, y: h - ey),
                BoltPosition(x: w / 2, y: h - ey),
                BoltPosition(x: w - ex, y: h - ey)
            ]
        case .eightBolt:
            return [
                BoltPosition(x: ex, y: ey),
                BoltPosition(x: w / 2, y: ey),
                BoltPosition(x: w - ex, y: ey),
                BoltPosition(x: ex, y: h / 2),
                BoltPosition(x: w - ex, y: h / 2),
                BoltPosition(x: ex, y: h - ey),
                BoltPosition(x: w / 2, y: h - ey),
                BoltPosition(x: w - ex, y: h - ey)
            ]
        }
    }

    var columnFootprint: CGRect {
        let w = effectivePlateWidth
        let h = effectivePlateHeight
        let cx = w / 2
        let cy = h / 2
        let half = columnSize / 2
        return CGRect(x: cx - half, y: cy - half, width: columnSize, height: columnSize)
    }

    // Bolt grid params for API (derive from pattern)
    private var boltGridRows: Int {
        switch boltPattern {
        case .fourCorner, .fourWide: return 2
        case .sixBolt: return 2
        case .eightBolt: return 3
        }
    }

    private var boltGridCols: Int {
        switch boltPattern {
        case .fourCorner, .fourWide: return 2
        case .sixBolt: return 3
        case .eightBolt: return 3
        }
    }

    private var boltSpacingX: Double {
        effectivePlateWidth - 2 * edgeDistance
    }

    private var boltSpacingY: Double {
        effectivePlateHeight - 2 * edgeDistance
    }

    var dxfFileURL: URL? {
        guard let dxfData = dxfData else { return nil }
        let url = FileManager.default.temporaryDirectory.appendingPathComponent("optimized_design.dxf")
        try? dxfData.write(to: url)
        return url
    }

    // MARK: - Actions

    func runOptimization() {
        isOptimizing = true
        statusMessage = "Optimizing... This may take a minute."
        hasError = false
        resultImage = nil
        dxfData = nil
        optimizationComplete = false

        let request = OptimizationRequest(
            plate_length: effectivePlateWidth,
            plate_width: effectivePlateHeight,
            column_size: columnSize,
            column_type: columnType.rawValue,
            bolt_rows: boltGridRows,
            bolt_cols: boltGridCols,
            bolt_dia: boltDia,
            bolt_spacing_x: boltSpacingX,
            bolt_spacing_y: boltSpacingY,
            loading_type: loadingType.rawValue,
            applied_load: appliedLoad,
            volfrac: volfrac,
            penal: penal,
            rmin: rmin
        )

        sendOptimizationRequest(request)
    }

    func shareResults() {
        showShareSheet = true
    }

    func exportDXF() {
        showDXFShareSheet = true
    }

    func resetResults() {
        resultImage = nil
        dxfData = nil
        statusMessage = ""
        hasError = false
        optimizationComplete = false
    }

    // MARK: - Network

    private func sendOptimizationRequest(_ request: OptimizationRequest) {
        guard let url = URL(string: "\(apiBaseURL)/optimize") else {
            handleError("Invalid API URL")
            return
        }

        var urlRequest = URLRequest(url: url)
        urlRequest.httpMethod = "POST"
        urlRequest.setValue("application/json", forHTTPHeaderField: "Content-Type")
        urlRequest.timeoutInterval = 180.0

        do {
            let jsonData = try JSONEncoder().encode(request)
            urlRequest.httpBody = jsonData
        } catch {
            handleError("Failed to encode request: \(error.localizedDescription)")
            return
        }

        URLSession.shared.dataTask(with: urlRequest) { [weak self] data, response, error in
            DispatchQueue.main.async {
                guard let self = self else { return }

                self.isOptimizing = false

                if let error = error {
                    self.handleError("Network error: \(error.localizedDescription)")
                    return
                }

                guard let httpResponse = response as? HTTPURLResponse else {
                    self.handleError("Invalid server response")
                    return
                }

                guard (200...299).contains(httpResponse.statusCode) else {
                    self.handleError("Server error (HTTP \(httpResponse.statusCode))")
                    return
                }

                guard let data = data else {
                    self.handleError("No data received")
                    return
                }

                do {
                    let decoded = try JSONDecoder().decode(OptimizationResponse.self, from: data)

                    if decoded.success {
                        self.statusMessage = decoded.message
                        self.hasError = false
                        self.optimizationComplete = true

                        if let pngBase64 = decoded.png_base64,
                           let imageData = Data(base64Encoded: pngBase64),
                           let image = UIImage(data: imageData) {
                            self.resultImage = image
                        }

                        if let dxfBase64 = decoded.dxf_base64,
                           let data = Data(base64Encoded: dxfBase64) {
                            self.dxfData = data
                        }
                    } else {
                        self.handleError(decoded.message)
                    }
                } catch {
                    self.handleError("Failed to parse response: \(error.localizedDescription)")
                }
            }
        }.resume()
    }

    private func handleError(_ message: String) {
        isOptimizing = false
        statusMessage = message
        hasError = true
    }
}
