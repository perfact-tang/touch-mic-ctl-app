#import "Language.h"
#import <Cocoa/Cocoa.h>
#import <IOBluetooth/IOBluetooth.h>
#import <AudioToolbox/AudioToolbox.h>
#import <CoreAudio/CoreAudio.h>

#import <ApplicationServices/ApplicationServices.h>
#import "InputSwitch.h"
#import "WifiServer.h"

typedef NS_ENUM(int, Request) { Waiting, Text, Function, ScreenShot, ImageUpload, Finished };

static void sendFn(int count) {
    CGEventRef down = CGEventCreateKeyboardEvent(NULL, 0x3f, true);
    CGEventRef up = CGEventCreateKeyboardEvent(NULL, 0x3f, false);
    if (down && up) {
        CGEventSetType(down,kCGEventFlagsChanged);
        CGEventSetFlags(down,kCGEventFlagMaskSecondaryFn);
        CGEventSetType(up,kCGEventFlagsChanged);
        CGEventSetFlags(up,0);
        CGEventPost(kCGHIDEventTap,down);
        CGEventPost(kCGHIDEventTap,up);
    }
    if (down) CFRelease(down);
    if (up) CFRelease(up);
    if (count > 1) dispatch_after(dispatch_time(DISPATCH_TIME_NOW,80*NSEC_PER_MSEC),
        dispatch_get_main_queue(), ^{ sendFn(count-1); });
}

@interface Receiver : NSObject <NSApplicationDelegate, IOBluetoothRFCOMMChannelDelegate, WifiServerDelegate> {
    IOBluetoothSDPServiceRecord *record;
    IOBluetoothUserNotification *notification;
    IOBluetoothRFCOMMChannel *link;
    NSMutableData *incoming;
    NSMutableData *outgoing;
    AudioQueueRef audio;
    NSMutableArray<NSData *> *buffers;
    NSStatusItem *status;
    NSMenuItem *info;
    NSMenuItem *wifiToggle;
    NSMenuItem *wifiInfo;
    WifiServer *wifiServer;
    NSString *wifiPeer;
    NSString *statusKey;
    NSTimer *timeout;
    InputSwitch *inputSwitch;
    BOOL heard;
    Request request;
    int previous, frames;
}
@end

@implementation Receiver
- (void)display:(NSString *)key live:(BOOL)live {
    statusKey = key;
    NSString *message = TM(key);
    status.button.title = live ? @"● TouchMic" : @"TouchMic";
    status.button.toolTip = message;
    info.title = message;
    NSLog(@"%@", message);
}

- (void)applicationDidFinishLaunching:(NSNotification *)note {
    NSString *bundleId = NSBundle.mainBundle.bundleIdentifier;
    if (bundleId.length) {
        pid_t me = NSProcessInfo.processInfo.processIdentifier;
        for (NSRunningApplication *app in [NSRunningApplication runningApplicationsWithBundleIdentifier:bundleId]) {
            if (app.processIdentifier != me) {
                [app terminate];
            }
        }
    }
    inputSwitch = [InputSwitch new];
    wifiServer = [WifiServer new];
    wifiServer.delegate = self;
    status = [NSStatusBar.systemStatusBar statusItemWithLength:NSVariableStatusItemLength];
    if ([NSUserDefaults.standardUserDefaults boolForKey:@"TouchMicWifiEnabled"]) {
        [wifiServer start];
    }
    [self rebuildMenu];
    [self listen];
    dispatch_after(dispatch_time(DISPATCH_TIME_NOW, 500 * NSEC_PER_MSEC), dispatch_get_main_queue(), ^{
        [self checkPermissionsInteractive:NO];
    });
}

- (void)checkPermissionsMenu {
    [self checkPermissionsInteractive:YES];
}

- (void)checkPermissionsInteractive:(BOOL)showWhenOk {
    BOOL hasAx = CGPreflightPostEventAccess();
    BOOL hasScr = CGPreflightScreenCaptureAccess();
    if (hasAx && hasScr) {
        if (showWhenOk) {
            NSAlert *ok = [NSAlert new];
            ok.messageText = TM(@"perm_ok_title");
            ok.informativeText = TM(@"perm_ok_body");
            [ok addButtonWithTitle:@"OK"];
            [NSApp activateIgnoringOtherApps:YES];
            [ok runModal];
        }
        return;
    }
    if (!hasAx) CGRequestPostEventAccess();
    if (!hasScr) CGRequestScreenCaptureAccess();

    NSMutableArray<NSString *> *lines = [NSMutableArray array];
    if (!hasAx) [lines addObject:TM(@"perm_ax_item")];
    if (!hasScr) [lines addObject:TM(@"perm_scr_item")];
    [lines addObject:@""];
    [lines addObject:TM(@"perm_footer")];

    NSAlert *alert = [NSAlert new];
    alert.alertStyle = NSAlertStyleInformational;
    alert.messageText = TM(@"perm_title");
    alert.informativeText = [lines componentsJoinedByString:@"\n"];

    NSMutableArray<NSString *> *actions = [NSMutableArray array];
    if (!hasAx) {
        [alert addButtonWithTitle:TM(@"perm_open_ax")];
        [actions addObject:@"x-apple.systempreferences:com.apple.preference.security?Privacy_Accessibility"];
    }
    if (!hasScr) {
        [alert addButtonWithTitle:TM(@"perm_open_scr")];
        [actions addObject:@"x-apple.systempreferences:com.apple.preference.security?Privacy_ScreenCapture"];
    }
    [alert addButtonWithTitle:TM(@"perm_later")];

    [NSApp activateIgnoringOtherApps:YES];
    NSModalResponse resp = [alert runModal];
    NSInteger idx = resp - NSAlertFirstButtonReturn;
    if (idx >= 0 && idx < (NSInteger)actions.count) {
        [NSWorkspace.sharedWorkspace openURL:[NSURL URLWithString:actions[idx]]];
    }
}

- (void)updateWifiMenu {
    wifiToggle.state = wifiServer.running ? NSControlStateValueOn : NSControlStateValueOff;
    if (!wifiServer.running) {
        wifiInfo.title = TM(@"wifi_off");
    } else if (wifiPeer.length) {
        wifiInfo.title = [NSString stringWithFormat:TM(@"wifi_connected"), wifiPeer];
    } else {
        wifiInfo.title = [NSString stringWithFormat:TM(@"wifi_ready"), wifiServer.pin];
    }
}

- (void)toggleWifi:(id)sender {
    BOOL enable = !wifiServer.running;
    if (enable) {
        if (![wifiServer start]) enable = NO;
    } else {
        [wifiServer stop];
        wifiPeer = nil;
    }
    [NSUserDefaults.standardUserDefaults setBool:enable forKey:@"TouchMicWifiEnabled"];
    [self updateWifiMenu];
}

- (void)wifiStatusChanged:(NSString *)peer {
    wifiPeer = peer;
    [self updateWifiMenu];
}

- (BOOL)wifiStageText:(NSString *)text {
    return [self stage:text];
}

- (BOOL)wifiSendFn:(uint8_t)count {
    if (!CGPreflightPostEventAccess()) {
        CGRequestPostEventAccess();
        return NO;
    }
    sendFn(count);
    return YES;
}

- (NSURL *)receivedImagesURL {
    NSURL *pics = [NSFileManager.defaultManager URLsForDirectory:NSPicturesDirectory inDomains:NSUserDomainMask].firstObject;
    NSURL *dir = [pics URLByAppendingPathComponent:@"TouchMic" isDirectory:YES];
    if (dir) {
        [NSFileManager.defaultManager createDirectoryAtURL:dir withIntermediateDirectories:YES attributes:nil error:nil];
    }
    return dir;
}

- (void)openImagesFolder {
    NSURL *dir = [self receivedImagesURL];
    if (dir) [NSWorkspace.sharedWorkspace openURL:dir];
}

- (NSData *)wifiCaptureScreenshot {
    if (!CGPreflightScreenCaptureAccess()) {
        dispatch_async(dispatch_get_main_queue(), ^{ CGRequestScreenCaptureAccess(); });
        return nil;
    }
    NSString *tmpPath = [NSTemporaryDirectory() stringByAppendingPathComponent:
                         [NSString stringWithFormat:@"touchmic-shot-%@.jpg", NSUUID.UUID.UUIDString]];
    NSTask *task = [NSTask new];
    task.executableURL = [NSURL fileURLWithPath:@"/usr/sbin/screencapture"];
    task.arguments = @[@"-x", @"-m", @"-t", @"jpg", tmpPath];
    NSError *err = nil;
    if ([task launchAndReturnError:&err]) {
        [task waitUntilExit];
        if (task.terminationStatus == 0) {
            NSData *data = [NSData dataWithContentsOfFile:tmpPath];
            [NSFileManager.defaultManager removeItemAtPath:tmpPath error:nil];
            if (data.length > 0) return data;
        }
    }
    [NSFileManager.defaultManager removeItemAtPath:tmpPath error:nil];
    return nil;
}

- (NSInteger)wifiStageImage:(NSData *)data ext:(NSString *)ext {
    NSURL *dir = [self receivedImagesURL];
    if (!dir || !data.length) return 0;
    NSString *clean = [ext.lowercaseString isEqualToString:@"png"] ? @"png" : @"jpg";
    NSDateFormatter *fmt = [NSDateFormatter new];
    fmt.dateFormat = @"yyyyMMdd-HHmmss";
    NSString *stamp = [fmt stringFromDate:[NSDate date]];
    NSURL *dest = [dir URLByAppendingPathComponent:[NSString stringWithFormat:@"TouchMic-%@.%@", stamp, clean]];
    int idx = 1;
    while ([NSFileManager.defaultManager fileExistsAtPath:dest.path]) {
        dest = [dir URLByAppendingPathComponent:[NSString stringWithFormat:@"TouchMic-%@-%d.%@", stamp, idx++, clean]];
    }
    if (![data writeToURL:dest atomically:YES]) return 0;
    NSImage *image = [[NSImage alloc] initWithData:data];
    if (image) {
        NSPasteboard *board = NSPasteboard.generalPasteboard;
        [board clearContents];
        if ([board writeObjects:@[image]]) return 1;
    }
    return 2;
}

- (void)rebuildMenu {
    NSMenu *menu = [[NSMenu alloc] init];
    info = [menu addItemWithTitle:TM(@"starting") action:nil keyEquivalent:@""];
    [menu addItemWithTitle:TM(@"input") action:nil keyEquivalent:@""];
    [menu addItem:[NSMenuItem separatorItem]];
    wifiToggle = [menu addItemWithTitle:TM(@"wifi_allow") action:@selector(toggleWifi:) keyEquivalent:@""];
    wifiToggle.target = self;
    wifiInfo = [menu addItemWithTitle:TM(@"wifi_off") action:nil keyEquivalent:@""];
    [self updateWifiMenu];
    [menu addItem:[NSMenuItem separatorItem]];
    if (!LoopbackUID()) {
        [menu addItemWithTitle:TM(@"driver") action:@selector(driver) keyEquivalent:@""].target = self;
    }
    [menu addItemWithTitle:TM(@"open_sound") action:@selector(soundSettings) keyEquivalent:@""].target = self;
    [menu addItemWithTitle:TM(@"open_images") action:@selector(openImagesFolder) keyEquivalent:@""].target = self;
    [menu addItemWithTitle:TM(@"check_perms") action:@selector(checkPermissionsMenu) keyEquivalent:@""].target = self;
    NSMenuItem *language = [menu addItemWithTitle:TM(@"language") action:nil keyEquivalent:@""];
    NSMenu *options = [[NSMenu alloc] initWithTitle:language.title];
    NSArray *codes = @[@"system", @"zh-Hans", @"ja", @"en"];
    NSArray *titles = @[TM(@"system"), @"简体中文", @"日本語", @"English"];
    for (NSUInteger i = 0; i < codes.count; i++) {
        NSMenuItem *choice = [options addItemWithTitle:titles[i] action:@selector(selectLanguage:) keyEquivalent:@""];
        choice.target = self;
        choice.representedObject = codes[i];
        choice.state = [codes[i] isEqual:InterfaceChoice()] ? NSControlStateValueOn : NSControlStateValueOff;
    }
    language.submenu = options;
    [menu addItemWithTitle:TM(@"restart") action:@selector(listen) keyEquivalent:@""].target = self;
    [menu addItemWithTitle:TM(@"quit") action:@selector(terminate:) keyEquivalent:@"q"];
    status.menu = menu;
    if (statusKey) status.button.toolTip = info.title = TM(statusKey);
}

- (void)selectLanguage:(NSMenuItem *)sender {
    [NSUserDefaults.standardUserDefaults setObject:sender.representedObject forKey:@"TouchMicLanguage"];
    [self rebuildMenu];
    [inputSwitch refreshLanguage];
}

- (void)driver {
    [NSWorkspace.sharedWorkspace openURL:[NSURL URLWithString:@"https://existential.audio/blackhole/"]];
}

- (void)soundSettings {
    [NSWorkspace.sharedWorkspace openURL:[NSURL URLWithString:@"x-apple.systempreferences:com.apple.Sound-Settings.extension"]];
}

- (void)shutdown {
    [self disconnect];
    [notification unregister];
    notification = nil;
    [record removeServiceRecord];
    record = nil;
}

- (void)applicationWillTerminate:(NSNotification *)note {
    [wifiServer stop];
    [self shutdown];
}

- (void)listen {
    [self shutdown];
    [self display:@"bt_start" live:NO];
    uuid_t raw;
    [[[NSUUID alloc] initWithUUIDString:@"a94845f2-540e-4f93-b3e0-a575fb9b1e13"] getUUIDBytes:raw];
    NSData *uuid = [NSData dataWithBytes:raw length:16];
    // Avoid immediately reusing a stale macOS channel after a process restart.
    NSUserDefaults *defaults = NSUserDefaults.standardUserDefaults;
    NSInteger last = [defaults integerForKey:@"lastChannel"];
    NSInteger requested = last >= 18 && last < 29 ? last + 1 : 18;
    NSDictionary *port = @{@"DataElementType":@1, @"DataElementSize":@1, @"DataElementValue":@(requested)};
    record = [IOBluetoothSDPServiceRecord publishedServiceRecordWithDictionary:@{
        @"0001": @[uuid],
        @"0004": @[@[[IOBluetoothSDPUUID uuid16:0x0100]], @[[IOBluetoothSDPUUID uuid16:0x0003],port]],
        @"0005": @[[IOBluetoothSDPUUID uuid16:0x1002]],
        @"0100": @"TouchMic Audio"
    }];
    BluetoothRFCOMMChannelID channel = 0;
    if (record && [record getRFCOMMChannelID:&channel] == kIOReturnSuccess && channel) {
        [defaults setInteger:channel forKey:@"lastChannel"];
        NSLog(@"TouchMic RFCOMM channel %d",channel);
        notification = [IOBluetoothRFCOMMChannel registerForChannelOpenNotifications:self
            selector:@selector(opened:channel:) withChannelID:channel
            direction:kIOBluetoothUserNotificationChannelDirectionIncoming];
    }
    if (!notification) {
        [self display:@"bt_error" live:NO];
        return;
    }
    [self display:LoopbackUID() ? @"ready" : @"text_only" live:NO];
}

- (void)disconnect {
    [timeout invalidate];
    timeout = nil;
    IOBluetoothRFCOMMChannel *old = link;
    link = nil;
    [old setDelegate:nil];
    if (old.isOpen) [old closeChannel];
    incoming = nil;
    outgoing = nil;
    if (audio) {
        AudioQueueRef queue = audio;
        audio = NULL;
        // Dispose waits for outstanding main-queue callbacks. Waiting on that same
        // queue would freeze Bluetooth and the menu bar after the first session.
        dispatch_async(dispatch_get_global_queue(QOS_CLASS_USER_INITIATED, 0), ^{
            AudioQueueDispose(queue, true);
        });
    }
    [inputSwitch stop];
    request = Waiting;
    heard = NO;
    buffers = nil;
    frames = previous = 0;
}

- (BOOL)prepareAudio {
    NSString *uid = LoopbackUID();
    if (!uid) return NO;
    AudioStreamBasicDescription fmt = {48000, kAudioFormatLinearPCM,
        kAudioFormatFlagIsSignedInteger | kAudioFormatFlagIsPacked, 4, 1, 4, 2, 16, 0};
    buffers = [NSMutableArray new];
    __weak Receiver *owner = self;
    OSStatus err = AudioQueueNewOutputWithDispatchQueue(&audio, &fmt, 0,
        dispatch_get_main_queue(), ^(AudioQueueRef q, AudioQueueBufferRef b) {
            [owner fill:q buffer:b];
        });
    if (err) return NO;
    CFStringRef device = (__bridge CFStringRef)uid;
    if (AudioQueueSetProperty(audio, kAudioQueueProperty_CurrentDevice, &device, sizeof(device))) return NO;
    // Feed the queue continuously, even while the phone is negotiating or
    // Bluetooth is between bursts. Never let the output run out of buffers.
    for (int i=0; i<3; i++) {
        AudioQueueBufferRef b;
        if (AudioQueueAllocateBuffer(audio,3840,&b)) return NO;
        memset(b->mAudioData,0,3840);
        b->mAudioDataByteSize = 3840;
        if (AudioQueueEnqueueBuffer(audio,b,0,NULL)) return NO;
    }
    return AudioQueueStart(audio,NULL) == noErr;
}

- (void)fill:(AudioQueueRef)queue buffer:(AudioQueueBufferRef)b {
    if (queue != audio) return;
    NSData *data = buffers.firstObject;
    if (data) {
        memcpy(b->mAudioData, data.bytes, 3840);
        [buffers removeObjectAtIndex:0];
    } else {
        memset(b->mAudioData,0,3840);
    }
    b->mAudioDataByteSize = 3840;
    if (AudioQueueEnqueueBuffer(queue,b,0,NULL)) {
        [self disconnect];
        [self display:@"output_error" live:NO];
        return;
    }
    if (!data) return;
    if (++frames == 1) [self display:@"listening" live:YES];
    if (!heard) {
        static const uint8_t silence[3840] = {0};
        if (memcmp(data.bytes, silence, sizeof(silence))) {
            heard = YES;
            [inputSwitch sound];
        }
    }
    if (frames%10 == 0 && [link writeAsync:"\x06" length:1 refcon:NULL]) {
        [self disconnect];
        [self display:@"bt_lost" live:NO];
    }
}

- (void)opened:(IOBluetoothUserNotification *)note channel:(IOBluetoothRFCOMMChannel *)newLink {
    if (link || ![[newLink getDevice] isPaired]) { [newLink closeChannel]; return; }
    link = newLink;
    incoming = [NSMutableData data];
    timeout = [NSTimer timerWithTimeInterval:5 target:self selector:@selector(expired:) userInfo:nil repeats:NO];
    [NSRunLoop.mainRunLoop addTimer:timeout forMode:NSRunLoopCommonModes];
    if ([link setDelegate:self] != kIOReturnSuccess) [self disconnect];
    else NSLog(@"TouchMic RFCOMM connected");
}

- (void)expired:(NSTimer *)timer {
    [self disconnect];
    [self display:@"timeout" live:NO];
}

- (void)rfcommChannelClosed:(IOBluetoothRFCOMMChannel *)channel {
    if (link != channel) return;
    BOOL wasAudio = audio != NULL;
    [self disconnect];
    if (wasAudio) [self display:@"idle" live:NO];
}

- (BOOL)enqueue:(const uint8_t *)data {
    // One 20 ms frame, 16 kHz mono PCM16 to 48 kHz stereo PCM16.
    NSMutableData *samples = [NSMutableData dataWithLength:3840];
    int16_t *out = samples.mutableBytes;
    for (int i=0; i<640; i+=2) {
        int sample = (int16_t)(data[i] | data[i+1]<<8);
        for (int n=1; n<=3; n++) {
            int16_t value = (previous*(3-n)+sample*n)/3;
            *out++ = value;
            *out++ = value;
        }
        previous = sample;
    }
    if (buffers.count >= 8) [buffers removeObjectAtIndex:0];
    [buffers addObject:samples];
    return YES;
}

- (BOOL)stage:(NSString *)text {
    NSPasteboard *board = NSPasteboard.generalPasteboard;
    [board prepareForNewContentsWithOptions:NSPasteboardContentsCurrentHostOnly];
    return [board setString:text forType:NSPasteboardTypeString];
}

- (void)sendRFCOMMData:(NSData *)payload {
    if (!link || !payload.length) { [self disconnect]; return; }
    outgoing = [payload mutableCopy];
    [self flushOutgoing];
}

- (void)flushOutgoing {
    if (!link || !outgoing.length) return;
    BluetoothRFCOMMMTU mtu = [link getMTU];
    NSUInteger chunk = (mtu > 0 && mtu < 1024) ? mtu : 512;
    NSUInteger len = MIN(outgoing.length, chunk);
    NSData *slice = [outgoing subdataWithRange:NSMakeRange(0, len)];
    [outgoing replaceBytesInRange:NSMakeRange(0, len) withBytes:NULL length:0];
    timeout.fireDate = [NSDate dateWithTimeIntervalSinceNow:15];
    if ([link writeAsync:(void *)slice.bytes length:(UInt16)slice.length refcon:NULL]) {
        [self disconnect];
    }
}

- (void)rfcommChannelWriteComplete:(IOBluetoothRFCOMMChannel *)channel refcon:(void *)refcon status:(IOReturn)error {
    if (channel != link) return;
    if (error != kIOReturnSuccess) { [self disconnect]; return; }
    if (outgoing.length > 0) [self flushOutgoing];
}

- (void)readCommand {
    if (!incoming.length || request == Finished) return;
    char *response;
    if (request == Text) {
        if (incoming.length < 4) return;
        uint32_t size = OSSwapBigToHostInt32(*(const uint32_t *)incoming.bytes);
        if (!size || size > 16384 || incoming.length > 4+size) { [self disconnect]; return; }
        if (incoming.length < 4+size) return;
        const void *bytes = (const uint8_t *)incoming.bytes + 4;
        NSString *value = [[NSString alloc] initWithBytes:bytes length:size encoding:NSUTF8StringEncoding];
        if (!value.length || memchr(bytes,0,size) || ![self stage:value]) { [self disconnect]; return; }
        response = "TMC1PST!";
    } else if (request == ImageUpload) {
        timeout.fireDate = [NSDate dateWithTimeIntervalSinceNow:20];
        if (incoming.length < 1) return;
        uint8_t extLen = *(const uint8_t *)incoming.bytes;
        if (extLen < 1 || extLen > 8) { [self disconnect]; return; }
        if (incoming.length < (NSUInteger)(1 + extLen + 4)) return;
        const uint8_t *raw = (const uint8_t *)incoming.bytes;
        uint32_t size = OSSwapBigToHostInt32(*(const uint32_t *)(raw + 1 + extLen));
        if (!size || size > 16777216) { [self disconnect]; return; }
        NSUInteger total = (NSUInteger)(1 + extLen + 4) + (NSUInteger)size;
        if (incoming.length > total) { [self disconnect]; return; }
        if (incoming.length < total) return;
        NSString *ext = [[NSString alloc] initWithBytes:raw + 1 length:extLen encoding:NSASCIIStringEncoding] ?: @"jpg";
        NSData *imgData = [NSData dataWithBytes:raw + 1 + extLen + 4 length:size];
        NSInteger res = [self wifiStageImage:imgData ext:ext];
        response = (res == 1) ? "TMC1PST!" : (res == 2 ? "TMC1SAV!" : "TMC1ERR!");
    } else {
        uint8_t count = *(const uint8_t *)incoming.bytes;
        if (incoming.length != 1 || count < 1 || count > 20) { [self disconnect]; return; }
        if (CGPreflightPostEventAccess()) {
            sendFn(count);
            response = "TMC1OK!!";
        } else {
            response = "TMC1AX!!";
            dispatch_async(dispatch_get_main_queue(), ^{ CGRequestPostEventAccess(); });
        }
    }
    request = Finished;
    incoming.length = 0;
    if ([link writeAsync:response length:8 refcon:NULL]) [self disconnect];
}

- (void)rfcommChannelData:(IOBluetoothRFCOMMChannel *)channel data:(void *)data length:(size_t)length {
    if (channel != link) return;
    [incoming appendBytes:data length:length];
    timeout.fireDate = [NSDate dateWithTimeIntervalSinceNow:(request == ImageUpload ? 20 : 4)];
    if (!audio && request == Waiting) {
        if (incoming.length < 8) return;
        if (!memcmp(incoming.bytes,"TMC1TXT!",8)) request = Text;
        else if (!memcmp(incoming.bytes,"TMC1FUN!",8)) request = Function;
        else if (!memcmp(incoming.bytes,"TMC1PIC!",8)) request = ImageUpload;
        else if (!memcmp(incoming.bytes,"TMC1SCR!",8)) {
            request = Finished;
            [incoming replaceBytesInRange:NSMakeRange(0,8) withBytes:NULL length:0];
            timeout.fireDate = [NSDate dateWithTimeIntervalSinceNow:20];
            NSData *shot = [self wifiCaptureScreenshot];
            if (shot.length > 0 && shot.length <= 16777216) {
                NSMutableData *packet = [NSMutableData dataWithCapacity:12 + shot.length];
                [packet appendBytes:"TMC1IMG!" length:8];
                uint32_t netSize = OSSwapHostToBigInt32((uint32_t)shot.length);
                [packet appendBytes:&netSize length:4];
                [packet appendData:shot];
                [self sendRFCOMMData:packet];
            } else {
                if ([link writeAsync:"TMC1ERR!" length:8 refcon:NULL]) [self disconnect];
            }
            return;
        }
        else if (memcmp(incoming.bytes,"TMC1MIC!",8)) { [self disconnect]; return; }
        else if (![self prepareAudio]) {
            [self disconnect];
            [self display:@"open_error" live:NO];
            return;
        }
        if (audio) [inputSwitch start];
        [incoming replaceBytesInRange:NSMakeRange(0,8) withBytes:NULL length:0];
        if (request == ImageUpload) timeout.fireDate = [NSDate dateWithTimeIntervalSinceNow:20];
        if ([link writeAsync:audio ? "TMC1RDY!" : "TMC1INP!" length:8 refcon:NULL]) { [self disconnect]; return; }
    }
    if (request != Waiting) { [self readCommand]; return; }
    while (incoming.length >= 644) {
        const uint8_t *p = incoming.bytes;
        if (memcmp(p,"PCM!",4) || ![self enqueue:p+4]) {
            [self disconnect];
            [self display:@"interrupted" live:NO];
            return;
        }
        [incoming replaceBytesInRange:NSMakeRange(0,644) withBytes:NULL length:0];
    }
}
@end

int main(void) {
    @autoreleasepool {
        NSApplication *app = NSApplication.sharedApplication;
        Receiver *receiver = [Receiver new];
        app.delegate = receiver;
        [app run];
        [receiver shutdown];
    }
    return 0;
}
