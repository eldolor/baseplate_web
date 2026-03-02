import SwiftUI
import Foundation
import UIKit
import Combine

class OptimizerViewModel: ObservableObject {
    // API Configuration
    private let apiBaseURL = "https://vjr5prxnqvg7klw3nkidd346vy0xerqc.lambda-url.us-east-1.on.aws"
    
    // Email
    @Published var email: String = ""
    
    // Plate Dimensions
    @Published var plateLength: Double = 48.0
    @Published var plateWidth: Double = 48.0
    
    // Column Settings
    @Published var columnSize: Double = 12.0
    @Published var columnType: String = "Square"
    
    // Bolt Pattern
    @Published var boltRows: Int = 4
    @Published var boltCols: Int = 4
    @Published var boltDia: Double = 1.0
    @Published var boltSpacingX: Double = 8.0
    @Published var boltSpacingY: Double = 8.0
    
    // Loading
    @Published var loadingType: String = "Uniform distributed load"
    @Published var appliedLoad: Double = 1000.0
    
    // Optimization Parameters
    @Published var volfrac: Double = 0.5
    @Published var penal: Double = 3.0
    @Published var rmin: Double = 3.0
    
    // Results
    @Published var isOptimizing: Bool = false
    @Published var resultImage: UIImage?
    @Published var statusMessage: String = ""
    @Published var hasError: Bool = false
    
    func runOptimization() {
        guard !email.isEmpty else {
            statusMessage = "Please enter your email address"
            hasError = true
            return
        }
        
        guard isValidEmail(email) else {
            statusMessage = "Please enter a valid email address"
            hasError = true
            return
        }
        
        isOptimizing = true
        statusMessage = "Optimizing... This may take a minute."
        hasError = false
        resultImage = nil
        
        let request = OptimizationRequest(
            plate_length: plateLength,
            plate_width: plateWidth,
            column_size: columnSize,
            column_type: columnType,
            bolt_rows: boltRows,
            bolt_cols: boltCols,
            bolt_dia: boltDia,
            bolt_spacing_x: boltSpacingX,
            bolt_spacing_y: boltSpacingY,
            loading_type: loadingType,
            applied_load: appliedLoad,
            volfrac: volfrac,
            penal: penal,
            rmin: rmin,
            email: email
        )
        
        sendOptimizationRequest(request)
    }
    
    private func sendOptimizationRequest(_ request: OptimizationRequest) {
        guard let url = URL(string: "\(apiBaseURL)/optimize") else {
            handleError("Invalid API URL")
            return
        }
        
        var urlRequest = URLRequest(url: url)
        urlRequest.httpMethod = "POST"
        urlRequest.setValue("application/json", forHTTPHeaderField: "Content-Type")
        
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
                
                guard let data = data else {
                    self.handleError("No data received")
                    return
                }
                
                do {
                    let decoder = JSONDecoder()
                    let response = try decoder.decode(OptimizationResponse.self, from: data)
                    
                    if response.success {
                        self.statusMessage = response.message
                        self.hasError = false
                        
                        // Decode and display image
                        if let pngBase64 = response.png_base64,
                           let imageData = Data(base64Encoded: pngBase64),
                           let image = UIImage(data: imageData) {
                            self.resultImage = image
                        }
                    } else {
                        self.handleError(response.message)
                    }
                } catch {
                    self.handleError("Failed to parse response: \(error.localizedDescription)")
                }
            }
        }.resume()
    }
    
    private func handleError(_ message: String) {
        statusMessage = message
        hasError = true
    }
    
    private func isValidEmail(_ email: String) -> Bool {
        let emailRegex = "[A-Z0-9a-z._%+-]+@[A-Za-z0-9.-]+\\.[A-Za-z]{2,64}"
        let emailPredicate = NSPredicate(format:"SELF MATCHES %@", emailRegex)
        return emailPredicate.evaluate(with: email)
    }
}

// Data Models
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
    let email: String
}

struct OptimizationResponse: Codable {
    let success: Bool
    let message: String
    let png_base64: String?
    let dxf_base64: String?
    let svg_data: String?
}
