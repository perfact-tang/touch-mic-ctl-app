#import "Language.h"
#import "InputSwitch.h"
#import <CoreAudio/CoreAudio.h>

static AudioObjectPropertyAddress address(AudioObjectPropertySelector selector) {
    return (AudioObjectPropertyAddress){selector, kAudioObjectPropertyScopeGlobal, kAudioObjectPropertyElementMain};
}

static NSString *stringValue(AudioDeviceID device, AudioObjectPropertySelector selector) {
    AudioObjectPropertyAddress prop = address(selector);
    CFStringRef value = NULL;
    UInt32 size = sizeof(value);
    if (AudioObjectGetPropertyData(device, &prop, 0, NULL, &size, &value)) return nil;
    return CFBridgingRelease(value);
}

static AudioDeviceID current(void) {
    AudioDeviceID device = 0;
    UInt32 size = sizeof(device);
    AudioObjectPropertyAddress prop = address(kAudioHardwarePropertyDefaultInputDevice);
    if (AudioObjectGetPropertyData(kAudioObjectSystemObject, &prop, 0, NULL, &size, &device)) return 0;
    return device;
}

static NSArray<NSNumber *> *inputs(void) {
    AudioObjectPropertyAddress prop = address(kAudioHardwarePropertyDevices);
    UInt32 size = 0;
    if (AudioObjectGetPropertyDataSize(kAudioObjectSystemObject, &prop, 0, NULL, &size) || !size) return @[];
    NSMutableData *storage = [NSMutableData dataWithLength:size];
    AudioDeviceID *ids = storage.mutableBytes;
    if (AudioObjectGetPropertyData(kAudioObjectSystemObject, &prop, 0, NULL, &size, ids)) return @[];
    NSMutableArray *result = [NSMutableArray new];
    prop = address(kAudioDevicePropertyStreams);
    prop.mScope = kAudioDevicePropertyScopeInput;
    for (int i=0; i<size/sizeof(*ids); i++) {
        UInt32 bytes = 0;
        if (!AudioObjectGetPropertyDataSize(ids[i], &prop, 0, NULL, &bytes) && bytes)
            [result addObject:@(ids[i])];
    }
    return result;
}

static NSString *uid(AudioDeviceID device) { return stringValue(device,kAudioDevicePropertyDeviceUID); }
static NSString *name(AudioDeviceID device) { return stringValue(device,kAudioObjectPropertyName); }

NSString *LoopbackUID(void) {
    for (NSNumber *item in inputs())
        if ([name(item.unsignedIntValue) isEqualToString:@"BlackHole 2ch"]) return uid(item.unsignedIntValue);
    return nil;
}

@implementation InputSwitch {
    NSPanel *panel;
    NSString *expected, *destination;
    BOOL streaming;
}

- (void)dismiss {
    [panel orderOut:nil];
    panel = nil;
    expected = destination = nil;
}

- (void)confirm {
    NSString *next = destination;
    BOOL unchanged = [uid(current()) isEqualToString:expected];
    [self dismiss];
    if (!unchanged) return;
    for (NSNumber *item in inputs()) {
        AudioDeviceID device = item.unsignedIntValue;
        if (![uid(device) isEqualToString:next]) continue;
        AudioObjectPropertyAddress prop = address(kAudioHardwarePropertyDefaultInputDevice);
        if (!AudioObjectSetPropertyData(kAudioObjectSystemObject,&prop,0,NULL,sizeof(device),&device)) return;
    }
    [NSWorkspace.sharedWorkspace openURL:[NSURL URLWithString:@"x-apple.systempreferences:com.apple.Sound-Settings.extension"]];
}

- (void)ask:(AudioDeviceID)target from:(NSString *)source {
    expected = source;
    destination = target ? uid(target) : nil;
    // Never run a modal loop or activate the menu app over the user's input field.
    panel = [[NSPanel alloc] initWithContentRect:NSMakeRect(0,0,472,162)
        styleMask:NSWindowStyleMaskNonactivatingPanel|NSWindowStyleMaskTitled
        backing:NSBackingStoreBuffered defer:NO];
    panel.title = @"TouchMic";
    panel.level = NSFloatingWindowLevel;
    panel.collectionBehavior = NSWindowCollectionBehaviorMoveToActiveSpace | NSWindowCollectionBehaviorFullScreenAuxiliary;
    NSTextField *title = [NSTextField labelWithString:streaming ?
        TM(@"detected") : TM(@"mic_off")];
    title.font = [NSFont boldSystemFontOfSize:16];
    title.frame = NSMakeRect(22,115,428,24);
    [panel.contentView addSubview:title];
    NSString *description = streaming ? TM(@"switch_to") :
        target ? [NSString stringWithFormat:TM(@"restore"), name(target)] :
        TM(@"missing");
    NSTextField *body = [NSTextField wrappingLabelWithString:description];
    body.frame = NSMakeRect(22,52,428,58);
    [panel.contentView addSubview:body];
    NSButton *cancel = [NSButton buttonWithTitle:TM(@"later") target:self action:@selector(dismiss)];
    NSButton *ok = [NSButton buttonWithTitle:target ? TM(@"switch") : TM(@"sound") target:self action:@selector(confirm)];
    cancel.frame = NSMakeRect(201,12,118,34);
    ok.frame = NSMakeRect(320,12,132,34);
    [panel.contentView addSubview:cancel];
    [panel.contentView addSubview:ok];
    [panel center];
    [panel orderFrontRegardless];
}

- (void)refreshLanguage {
    if (!panel) return;
    NSString *before = expected, *after = destination;
    [self dismiss];
    if (![uid(current()) isEqualToString:before]) return;
    for (NSNumber *item in inputs()) {
        if ([uid(item.unsignedIntValue) isEqualToString:after]) {
            [self ask:item.unsignedIntValue from:before];
            return;
        }
    }
    if (!streaming) [self ask:0 from:before];
}

- (void)remember {
    NSString *source = uid(current());
    NSString *loop = LoopbackUID();
    if (source && loop && ![source isEqualToString:loop])
        [NSUserDefaults.standardUserDefaults setObject:source forKey:@"priorInputUID"];
}

- (void)start {
    [self dismiss];
    streaming = YES;
    [self remember];
}

- (void)sound {
    if (!streaming) return;
    [self remember];
    NSString *source = uid(current());
    if (!source) return;
    for (NSNumber *item in inputs()) {
        AudioDeviceID device = item.unsignedIntValue;
        if ([name(device) isEqualToString:@"BlackHole 2ch"] && ![uid(device) isEqualToString:source]) {
            [self ask:device from:source];
            return;
        }
    }
}

- (void)stop {
    if (!streaming) return;
    streaming = NO;
    [self dismiss];
    NSString *source = uid(current());
    if (![source isEqualToString:LoopbackUID()]) return;
    NSString *prior = [NSUserDefaults.standardUserDefaults stringForKey:@"priorInputUID"];
    AudioDeviceID fallback = 0;
    for (NSNumber *item in inputs()) {
        AudioDeviceID device = item.unsignedIntValue;
        if ([uid(device) isEqualToString:source]) continue;
        if ([uid(device) isEqualToString:prior]) { fallback = device; break; }
        AudioObjectPropertyAddress prop = address(kAudioDevicePropertyTransportType);
        UInt32 type = 0, size = sizeof(type);
        if (!AudioObjectGetPropertyData(device,&prop,0,NULL,&size,&type) &&
            type == kAudioDeviceTransportTypeBuiltIn) fallback = device;
    }
    [self ask:fallback from:source];
}
@end
