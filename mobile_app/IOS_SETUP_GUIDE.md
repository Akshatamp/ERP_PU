# iOS Setup Guide for CampusOS

## ⚠️ Important: Mac Required

iOS development **requires a Mac computer** with Xcode. The following steps can only be completed on macOS. You are currently on Windows, so please follow this guide when you have access to a Mac.

## Prerequisites

1. **Mac Computer** with macOS 13.0 or later
2. **Xcode 15.0 or later** (from Mac App Store)
3. **Apple Developer Account** ($99/year) - Required for App Store distribution
4. **CocoaPods** - Ruby dependency manager for iOS
5. **Firebase Console** access

## Step 1: Install CocoaPods

Open Terminal on your Mac and run:

```bash
sudo gem install cocoapods
```

## Step 2: Install iOS Dependencies

Navigate to the iOS directory in your project:

```bash
cd mobile_app/ios
pod install
```

This will install all the Firebase and other iOS dependencies defined in the Podfile.

## Step 3: Open Xcode Project

After pod install completes, open the Xcode workspace:

```bash
open Runner.xcworkspace
```

**Important**: Always open `.xcworkspace`, not `.xcodeproj` - this is required for CocoaPods projects.

## Step 4: Configure Xcode Project

### 4.1 Set Development Team

1. In Xcode, select the **Runner** project in the left sidebar
2. Select the **Runner** target
3. Go to the **Signing & Capabilities** tab
4. Under **Team**, select your Apple Developer account
5. Set **Bundle Identifier** to: `com.haegl.campusos`

### 4.2 Configure Capabilities

Add the following capabilities in the **Signing & Capabilities** tab:

1. **Push Notifications** - For FCM
2. **Background Modes** - and select:
   - Background fetch
   - Remote notifications

### 4.3 Set Deployment Target

1. In the **General** tab
2. Set **Minimum Deployments** to **iOS 13.0** to match the Xcode project and CocoaPods deployment targets.

## Step 5: Firebase Configuration

### 5.1 Get GoogleService-Info.plist

1. Go to [Firebase Console](https://console.firebase.google.com/)
2. Select your Firebase project
3. Go to **Project Settings** (gear icon)
4. Click **Add App** → **iOS**
5. Enter bundle identifier: `com.haegl.campusos`
6. Download `GoogleService-Info.plist`

### 5.2 Replace Placeholder File

1. Copy the downloaded `GoogleService-Info.plist`
2. Replace the placeholder file at: `mobile_app/ios/Runner/GoogleService-Info.plist`
3. In Xcode, ensure the file is added to the **Runner** target

### 5.3 Configure APNs (Apple Push Notification Service)

1. In Firebase Console → Project Settings → Cloud Messaging
2. Upload your APNs authentication key
3. Generate an APNs key from [Apple Developer Portal](https://developer.apple.com/account/resources/authkeys/list)

## Step 6: Build and Test

### 6.1 Test on iOS Simulator

```bash
cd mobile_app
flutter run -d ios
```

Or select an iOS simulator in Xcode and click the Run button.

### 6.2 Test on Physical Device

1. Connect your iPhone/iPad to Mac via USB
2. Trust the computer on your device
3. In Xcode, select your device from the device dropdown
4. Click Run or run: `flutter run -d <device_id>`

## Step 7: Verify Features

Test the following features on iOS:

- ✅ App launches successfully
- ✅ Login works with backend API
- ✅ Push notifications received
- ✅ File picker works (camera, photo library)
- ✅ Notifications display correctly
- ✅ All screens render properly

## Step 8: Archive for Distribution

### 8.1 Archive the App

1. In Xcode, select **Product** → **Archive**
2. Wait for the archive to complete
3. The Organizer window will open

### 8.2 Upload to App Store Connect

1. In Organizer, select your archive
2. Click **Distribute App**
3. Choose **App Store Connect**
4. Follow the prompts to upload

### 8.3 Configure App Store Connect

1. Go to [App Store Connect](https://appstoreconnect.apple.com/)
2. Create a new app entry
3. Fill in app information:
   - Name: CampusOS
   - Bundle ID: com.haegl.campusos
   - SKU: campusos-001
   - Platform: iOS
4. Upload screenshots (required)
5. Set pricing and availability
6. Submit for review

## Common Issues

### CocoaPods Installation Fails

```bash
# Update Ruby gems
sudo gem update --system
sudo gem install cocoapods
```

### Pod Install Errors

```bash
# Clean and reinstall
cd ios
pod deintegrate
pod install
```

### Build Errors

```bash
# Clean Flutter build
flutter clean
flutter pub get
cd ios
pod install
```

### Code Signing Issues

- Ensure you have a valid Apple Developer account
- Check that your provisioning profiles are installed
- Verify bundle identifier matches your developer account

### Firebase Errors

- Verify `GoogleService-Info.plist` is correctly configured
- Check that APNs key is properly uploaded to Firebase
- Ensure bundle identifier matches Firebase Console

## Files Configured

The following files have been pre-configured for iOS:

1. ✅ `ios/Podfile` - CocoaPods dependencies
2. ✅ `ios/Runner/Info.plist` - App permissions and configuration
3. ✅ `ios/Runner/AppDelegate.swift` - Firebase initialization
4. ✅ `ios/Runner/GoogleService-Info.plist` - Firebase configuration (placeholder)
5. ✅ `ios/Runner/Assets.xcassets` - App icons (generated)

## Next Steps After Mac Setup

1. Complete the steps above on a Mac
2. Test thoroughly on iOS simulator and physical device
3. Fix any platform-specific issues that arise
4. Archive and submit to App Store
5. Set up TestFlight for beta testing

## Support

For issues specific to iOS development:
- [Flutter iOS Documentation](https://docs.flutter.dev/platform-integration/ios)
- [Apple Developer Documentation](https://developer.apple.com/documentation/)
- [Firebase iOS Documentation](https://firebase.google.com/docs/ios/setup)
