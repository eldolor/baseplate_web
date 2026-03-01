import SwiftUI

struct ContentView: View {
    @StateObject private var viewModel = OptimizerViewModel()
    
    var body: some View {
        NavigationView {
            ScrollView {
                VStack(alignment: .leading, spacing: 20) {
                    // Header
                    Text("Base Plate Topology Optimizer")
                        .font(.title.bold())
                        .padding(.bottom)
                    
                    // Email Input
                    GroupBox(label: Label("Email Address", systemImage: "envelope.fill")) {
                        TextField("your.email@example.com", text: $viewModel.email)
                            .textFieldStyle(RoundedBorderTextFieldStyle())
                            .textContentType(.emailAddress)
                            .keyboardType(.emailAddress)
                            .autocapitalization(.none)
                    }
                    
                    // Plate Dimensions
                    GroupBox(label: Label("Plate Dimensions", systemImage: "rectangle")) {
                        VStack(spacing: 15) {
                            SliderView(title: "Length", value: $viewModel.plateLength, range: 10...100, unit: "in")
                            SliderView(title: "Width", value: $viewModel.plateWidth, range: 10...100, unit: "in")
                        }
                    }
                    
                    // Column Settings
                    GroupBox(label: Label("Column", systemImage: "square.dashed")) {
                        VStack(spacing: 15) {
                            SliderView(title: "Size", value: $viewModel.columnSize, range: 5...30, unit: "in")
                            
                            Picker("Type", selection: $viewModel.columnType) {
                                Text("Square").tag("Square")
                                Text("Round").tag("Round")
                            }
                            .pickerStyle(SegmentedPickerStyle())
                        }
                    }
                    
                    // Bolt Pattern
                    GroupBox(label: Label("Bolt Pattern", systemImage: "circle.grid.cross")) {
                        VStack(spacing: 15) {
                            StepperView(title: "Rows", value: $viewModel.boltRows, range: 2...10)
                            StepperView(title: "Columns", value: $viewModel.boltCols, range: 2...10)
                            SliderView(title: "Diameter", value: $viewModel.boltDia, range: 0.5...3.0, unit: "in")
                            SliderView(title: "Spacing X", value: $viewModel.boltSpacingX, range: 2...20, unit: "in")
                            SliderView(title: "Spacing Y", value: $viewModel.boltSpacingY, range: 2...20, unit: "in")
                        }
                    }
                    
                    // Loading
                    GroupBox(label: Label("Loading", systemImage: "arrow.down.circle")) {
                        VStack(spacing: 15) {
                            Picker("Type", selection: $viewModel.loadingType) {
                                Text("Uniform distributed").tag("Uniform distributed load")
                                Text("Point load").tag("Point load")
                            }
                            .pickerStyle(SegmentedPickerStyle())
                            
                            SliderView(title: "Applied Load", value: $viewModel.appliedLoad, range: 100...10000, unit: "lbs")
                        }
                    }
                    
                    // Optimization Parameters
                    GroupBox(label: Label("Optimization", systemImage: "slider.horizontal.3")) {
                        VStack(spacing: 15) {
                            SliderView(title: "Volume Fraction", value: $viewModel.volfrac, range: 0.1...0.9, unit: "")
                            SliderView(title: "Penalty", value: $viewModel.penal, range: 1.0...5.0, unit: "")
                            SliderView(title: "Filter Radius", value: $viewModel.rmin, range: 1.0...10.0, unit: "")
                        }
                    }
                    
                    // Optimize Button
                    Button(action: {
                        viewModel.runOptimization()
                    }) {
                        HStack {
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
                        .padding()
                        .background(viewModel.email.isEmpty ? Color.gray : Color.blue)
                        .foregroundColor(.white)
                        .cornerRadius(10)
                    }
                    .disabled(viewModel.isOptimizing || viewModel.email.isEmpty)
                    
                    // Result Image
                    if let resultImage = viewModel.resultImage {
                        GroupBox(label: Label("Optimized Design", systemImage: "photo")) {
                            Image(uiImage: resultImage)
                                .resizable()
                                .scaledToFit()
                                .frame(maxWidth: .infinity)
                        }
                    }
                    
                    // Status Messages
                    if !viewModel.statusMessage.isEmpty {
                        Text(viewModel.statusMessage)
                            .font(.caption)
                            .foregroundColor(viewModel.hasError ? .red : .green)
                            .padding()
                            .frame(maxWidth: .infinity)
                            .background(viewModel.hasError ? Color.red.opacity(0.1) : Color.green.opacity(0.1))
                            .cornerRadius(8)
                    }
                }
                .padding()
            }
            .navigationTitle("Optimizer")
            .navigationBarTitleDisplayMode(.inline)
        }
    }
}

// Helper Views
struct SliderView: View {
    let title: String
    @Binding var value: Double
    let range: ClosedRange<Double>
    let unit: String
    
    var body: some View {
        VStack(alignment: .leading, spacing: 5) {
            HStack {
                Text(title)
                    .font(.subheadline)
                Spacer()
                Text("\(value, specifier: "%.1f") \(unit)")
                    .font(.subheadline)
                    .foregroundColor(.secondary)
            }
            Slider(value: $value, in: range)
        }
    }
}

struct StepperView: View {
    let title: String
    @Binding var value: Int
    let range: ClosedRange<Int>
    
    var body: some View {
        HStack {
            Text(title)
                .font(.subheadline)
            Spacer()
            Stepper("\(value)", value: $value, in: range)
                .font(.subheadline)
        }
    }
}

struct ContentView_Previews: PreviewProvider {
    static var previews: some View {
        ContentView()
    }
}
