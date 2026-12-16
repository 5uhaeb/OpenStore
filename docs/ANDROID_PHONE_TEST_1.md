# Android phone validation round 1

User-reported device results: Notes, QR Generator, Calculator, Memory Game and native Kotlin Tip Time passed; Pong failed. Device model, Android version and exact failure symptom were not supplied. 5/6 (83.3%) is the observed pass rate for this sample, not a general reliability claim.

Pong source uses document keydown/keyup and legacy keyCode for 1/2/0/Esc and Q/A/P/L. The likely issue is absent touch controls, not a demonstrated crash root cause. The opt-in reviewed JSON touch profile maps labels to native Android KeyEvents, dispatches down/up to the offline WebView, releases on cancel/pause, and enables overview scaling. No upstream web assets changed. The default wrapper remains unchanged when a profile is absent; cache identity includes the profile. No extra permissions or JS-native bridge. A first compilation exposed javac lambda metafactory incompatibility with the Android bootclasspath; anonymous listeners resolved it.

Pong V5: 113,696 bytes, SHA256 ca3847d3dfb0711bc5e16537af26cebf16916e272802ac3edf5d88f93f166bfd; 9.083 s cold build attempt after compiler fix; same package and signing cert as V4, version code 5. CRC and signatures v1/v2/v3 passed. All 35 original packaged web assets byte-identical. 280 tests and 8 subtests passed on Colab. This is not verified touch behavior until the user retests. Private Kaggle delivery: suhaebshaik/openstore-pong-touch-v5.

Example: add --touch-controls profiles/pong-touch.json to a reviewed direct web r2a.py build. Profiles are explicit rather than guessed; native keyboard dispatch and scaling may not suit every app. Cross-platform remains deferred.
