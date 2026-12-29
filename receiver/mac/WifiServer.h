#import <Foundation/Foundation.h>

@protocol WifiServerDelegate <NSObject>
- (void)wifiStatusChanged:(NSString *)statusText;
- (BOOL)wifiStageText:(NSString *)text;
- (BOOL)wifiSendFn:(uint8_t)count;
- (NSData *)wifiCaptureScreenshot;
- (NSInteger)wifiStageImage:(NSData *)data ext:(NSString *)ext;
@end

@interface WifiServer : NSObject
@property (nonatomic, weak) id<WifiServerDelegate> delegate;
@property (nonatomic, readonly) BOOL running;
@property (nonatomic, readonly, copy) NSString *pin;
@property (nonatomic, readonly, copy) NSString *deviceId;

- (BOOL)start;
- (void)stop;
@end
