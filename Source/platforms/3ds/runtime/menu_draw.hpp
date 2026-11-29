#pragma once

class dDlst_list_c;
class dDlst_base_c;
class dMenu_Collect3D_c;

enum class NativeMenuLayer { opaque, foreground, translucent };
void dDlst_setNativeMenuRoute(bool active, bool withModels = false);
void dDlst_setNativeMenuBackdrop(dDlst_base_c*);
void dDlst_drawNativeMenuBackdrop();
bool dDlst_hasNativeMenu();
bool dDlst_nativeMenuHasModels();
void dDlst_setNativeLivePreview(dMenu_Collect3D_c*);
void dDlst_drawNativeLivePreview();
void dDlst_drawNativeMenuLayer(dDlst_list_c&, NativeMenuLayer);

namespace dusk::native {
bool bottomMenuTapOpensCollection();
}
