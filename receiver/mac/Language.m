#import "Language.h"

NSString *InterfaceChoice(void) {
    NSString *choice = [NSUserDefaults.standardUserDefaults stringForKey:@"TouchMicLanguage"];
    if (choice && [@[@"zh-Hans", @"ja", @"en"] containsObject:choice]) return choice;
    return @"system";
}

NSString *InterfaceLanguage(void) {
    NSString *choice = InterfaceChoice();
    if (![choice isEqualToString:@"system"]) return choice;
    NSString *first = NSLocale.preferredLanguages.firstObject;
    if ([first hasPrefix:@"zh"]) return @"zh-Hans";
    if ([first hasPrefix:@"ja"]) return @"ja";
    return @"en";
}

NSString *TM(NSString *key) {
    NSString *path = [NSBundle.mainBundle pathForResource:InterfaceLanguage() ofType:@"lproj"];
    NSBundle *bundle = path ? [NSBundle bundleWithPath:path] : NSBundle.mainBundle;
    return [bundle localizedStringForKey:key value:key table:nil];
}
