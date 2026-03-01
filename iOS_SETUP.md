# Base Plate Optimizer - iOS App

## Overview
Native iOS app for topology optimization of base plates with email delivery of DXF, SVG, and PNG files.

## Architecture
- **iOS App** (Swift/SwiftUI): Native user interface
- **Backend API** (FastAPI/Python): Handles optimization calculations
- **Email Service** (AWS SES): Sends files to users

## Setup Instructions

### 1. Deploy Backend API

#### Option A: Deploy to AWS Lambda (Recommended)
```bash
# Update deploy_lambda.sh to deploy the FastAPI backend
cd /Users/shivam/baseplate_web
./deploy_backend_to_lambda.sh
```

#### Option B: Deploy to Streamlit Cloud (Quick Test)
The Streamlit app is already deployed at your Streamlit Cloud URL.

#### Option C: Deploy to EC2 or other server
```bash
# Install dependencies
pip install -r requirements.txt

# Run the FastAPI server
python backend_api.py
# API will run on http://0.0.0.0:8000
```

### 2. Configure AWS SES for Email

1. **Verify your sender email** in AWS SES Console:
   - Go to AWS SES Console > Verified identities
   - Click "Create identity"
   - Choose "Email address"
   - Enter your sending email (e.g., `noreply@yourdomain.com`)
   - Verify the email from AWS confirmation

2. **Move out of sandbox mode** (for production):
   - Submit a request to AWS Support to move out of SES sandbox
   - Or just verify recipient emails during testing

3. **Update the backend code**:
   - Edit `backend_api.py` line 141
   - Change `'noreply@yourdomain.com'` to your verified SES email

### 3. Build iOS App

#### Open in Xcode:

1. **Create Xcode project**:
   ```bash
   # On macOS with Xcode installed:
   open -a Xcode
   ```

2. **Create new iOS App project**:
   - File > New > Project
   - Choose "iOS" > "App"
   - Product Name: `BasePlateOptimizer`
   - Interface: SwiftUI
   - Language: Swift
   - Organization Identifier: `com.yourdomain`
   - Click "Next" and save

3. **Copy Swift files**:
   - Delete the default `ContentView.swift`
   - Add these files from `/Users/shivam/baseplate_web/BasePlateOptimizer/`:
     - `BasePlateOptimizerApp.swift`
     - `ContentView.swift`
     - `OptimizerViewModel.swift`

4. **Update API URL**:
   - Open `OptimizerViewModel.swift`
   - Line 6: Change `apiBaseURL` to your deployed backend URL
   - Example: `"https://your-api.lambda-url.us-east-1.on.aws"`

5. **Build and Run**:
   - Select target device (iPhone simulator or physical device)
   - Click the Play button or Cmd+R
   - App will launch

#### For Physical Device Testing:

1. Connect your iPhone via USB
2. In Xcode, select your device from the device list
3. You may need an Apple Developer account ($99/year)
4. Sign the app with your team in Signing & Capabilities

### 4. Test the Flow

1. Open the iOS app
2. Enter your email address
3. Adjust plate dimensions, bolt pattern, and optimization parameters
4. Tap "Run Optimization"
5. Wait for optimization (30-60 seconds)
6. Check your email for the DXF, SVG, and PNG files
7. Result image displays in the app

## Deployment

### Deploy Backend to Production

#### Using AWS Lambda:
```bash
# Create deployment script for FastAPI backend
cd /Users/shivam/baseplate_web

# Update backend_api.py if needed
# Deploy using Docker + Lambda
docker build -t baseplate-api-lambda -f Dockerfile.api .
docker tag baseplate-api-lambda:latest 624603752971.dkr.ecr.us-east-1.amazonaws.com/baseplate-api:latest
docker push 624603752971.dkr.ecr.us-east-1.amazonaws.com/baseplate-api:latest

aws lambda create-function \
  --function-name baseplate-api \
  --package-type Image \
  --code ImageUri=624603752971.dkr.ecr.us-east-1.amazonaws.com/baseplate-api:latest \
  --role arn:aws:iam::624603752971:role/baseplate-lambda-exec-role \
  --timeout 900 \
  --memory-size 3008 \
  --region us-east-1

# Create function URL
aws lambda create-function-url-config \
  --function-name baseplate-api \
  --auth-type NONE \
  --region us-east-1

# Add public invoke permission
aws lambda add-permission \
  --function-name baseplate-api \
  --statement-id FunctionURLAllowPublicAccess \
  --action lambda:InvokeFunctionUrl \
  --principal "*" \
  --function-url-auth-type NONE \
  --region us-east-1
```

### Deploy iOS App to App Store

1. **Enroll in Apple Developer Program** ($99/year)
2. **Create App Store Connect listing**
3. **Archive the app** in Xcode (Product > Archive)
4. **Upload to App Store Connect**
5. **Submit for review**

## File Structure

```
baseplate_web/
├── app.py                          # Original Streamlit app
├── backend_api.py                  # FastAPI backend for iOS
├── requirements.txt                # Python dependencies
├── BasePlateOptimizer/            # iOS App
│   ├── BasePlateOptimizerApp.swift
│   ├── ContentView.swift
│   └── OptimizerViewModel.swift
├── Dockerfile.lambda               # Lambda deployment
└── iOS_SETUP.md                   # This file
```

## Environment Variables

Backend API needs these AWS credentials:
- `AWS_ACCESS_KEY_ID`
- `AWS_SECRET_ACCESS_KEY`  
- `AWS_DEFAULT_REGION=us-east-1`

Configure in Lambda environment variables or local `.env` file.

## Troubleshooting

### Email not sending:
- Verify SES sender email is verified
- Check if recipient email is verified (if in SES sandbox)
- Check AWS SES sending quota
- Review CloudWatch logs for errors

### iOS app can't connect to API:
- Verify API URL in `OptimizerViewModel.swift`
- Check backend is running and accessible
- Test API endpoint with curl: `curl https://your-api/health`

### Optimization timeout:
- Increase Lambda timeout (currently 900s = 15 min)
- Reduce grid resolution in optimization
- Use smaller plate dimensions for testing

## Cost Estimation

- **AWS Lambda**: ~$0.20 per 1000 optimizations (with 3GB RAM, 60s avg)
- **AWS SES**: $0.10 per 1000 emails
- **Apple Developer**: $99/year
- **Total**: < $1/month for 1000 users

## Next Steps

1. ✅ Backend API created
2. ✅ iOS app structure created
3. ⏭️ Deploy backend to Lambda or EC2
4. ⏭️ Configure AWS SES for email
5. ⏭️ Open Xcode and build iOS app
6. ⏭️ Test optimization flow
7. ⏭️ Submit to App Store (optional)

## Support

For issues or questions, open an issue on GitHub or contact the developer.
