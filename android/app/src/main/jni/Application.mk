APP_OPTIM := release
APP_PLATFORM := android-26
APP_ABI := armeabi-v7a arm64-v8a x86 x86_64
# JNI natives are registered on com.behno.vpn.TProxy
APP_CFLAGS := -O3 -DPKGNAME=com/behno/vpn -DCLSNAME=TProxy
APP_SUPPORT_FLEXIBLE_PAGE_SIZES := true
NDK_TOOLCHAIN_VERSION := clang
