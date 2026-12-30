#include "../Layouts/Patches.hpp"
#include "../json.hpp"
#include "../Common.hpp"
#include <string>
#include <vector>
#include <unordered_map>

using namespace std;

unordered_map<string, vector<TextureReplacement>> Patches::textureReplacement::NxNameToList = {
{ "home", { { 
	.NxThemeName = "album",
	.BntxNames = { "RdtIcoPvr_00^s"} ,
	.NewColorFlags = 84215045,
	.FileName = "blyt/RdtBtnPvr.bflyt",
	.PaneName = "P_Pict_00",
	.W = 64,
	.H = 56,
	.Patch = { 
		.FileName = "blyt/RdtBtnPvr.bflyt",
		.Patches = { { 
			.PaneName = "P_Pict_00",
			.Position = Vector3{ 
				.X = 22,
				.Y = 13,
				.Z = 0
			},
			.Size = Vector2{ 
				.X = 64,
				.Y = 56
			},
			.UsdPatches = { { 
				.PropName = "C_W",
				.PropValues = { "100", "100", "100", "100"} ,
				.type = 1
			}} ,
		}, { 
			.PaneName = "N_02",
			.Visible = false,
		}, { 
			.PaneName = "N_01",
			.Visible = false,
		}, { 
			.PaneName = "P_Pict_01",
			.Visible = false,
		}, { 
			.PaneName = "P_Color",
			.Visible = false,
		}} ,
	},
	.MinFirmware = static_cast<ConsoleFirmware>(0)
}, { 
	.NxThemeName = "news",
	.BntxNames = { "RdtIcoNews_00^s", "RdtIcoNews_00_Home^s"} ,
	.NewColorFlags = 84215045,
	.FileName = "blyt/RdtBtnNtf.bflyt",
	.PaneName = "P_PictNtf_00",
	.W = 64,
	.H = 56,
	.Patch = { 
		.FileName = "blyt/RdtBtnNtf.bflyt",
		.Patches = { { 
			.PaneName = "P_PictNtf_00",
			.Size = Vector2{ 
				.X = 64,
				.Y = 56
			},
			.UsdPatches = { { 
				.PropName = "C_W",
				.PropValues = { "100", "100", "100", "100"} ,
				.type = 1
			}} ,
		}, { 
			.PaneName = "P_PictNtf_01",
			.Visible = false,
		}} ,
	},
	.MinFirmware = static_cast<ConsoleFirmware>(0)
}, { 
	.NxThemeName = "shop",
	.BntxNames = { "RdtIcoShop^s"} ,
	.NewColorFlags = 84215045,
	.FileName = "blyt/RdtBtnShop.bflyt",
	.PaneName = "P_Pict",
	.W = 64,
	.H = 56,
	.Patch = { 
		.FileName = "blyt/RdtBtnShop.bflyt",
		.Patches = { { 
			.PaneName = "P_Pict",
			.Size = Vector2{ 
				.X = 64,
				.Y = 56
			},
			.UsdPatches = { { 
				.PropName = "C_W",
				.PropValues = { "100", "100", "100", "100"} ,
				.type = 1
			}} ,
		}} ,
	},
	.MinFirmware = static_cast<ConsoleFirmware>(0)
}, { 
	.NxThemeName = "controller",
	.BntxNames = { "RdtIcoCtrl_00^s"} ,
	.NewColorFlags = 84215045,
	.FileName = "blyt/RdtBtnCtrl.bflyt",
	.PaneName = "P_Form",
	.W = 64,
	.H = 56,
	.Patch = { 
		.FileName = "blyt/RdtBtnCtrl.bflyt",
		.Patches = { { 
			.PaneName = "P_Form",
			.Size = Vector2{ 
				.X = 64,
				.Y = 56
			},
			.UsdPatches = { { 
				.PropName = "C_W",
				.PropValues = { "100", "100", "100", "100"} ,
				.type = 1
			}} ,
		}, { 
			.PaneName = "P_Stick",
			.Visible = false,
		}, { 
			.PaneName = "P_Y",
			.Visible = false,
		}, { 
			.PaneName = "P_X",
			.Visible = false,
		}, { 
			.PaneName = "P_A",
			.Visible = false,
		}, { 
			.PaneName = "P_B",
			.Visible = false,
		}} ,
	},
	.MinFirmware = static_cast<ConsoleFirmware>(0)
}, { 
	.NxThemeName = "settings",
	.BntxNames = { "RdtIcoSet^s"} ,
	.NewColorFlags = 84215045,
	.FileName = "blyt/RdtBtnSet.bflyt",
	.PaneName = "P_Pict",
	.W = 64,
	.H = 56,
	.Patch = { 
		.FileName = "blyt/RdtBtnSet.bflyt",
		.Patches = { { 
			.PaneName = "P_Pict",
			.Size = Vector2{ 
				.X = 64,
				.Y = 56
			},
			.UsdPatches = { { 
				.PropName = "C_W",
				.PropValues = { "100", "100", "100", "100"} ,
				.type = 1
			}} ,
		}} ,
	},
	.MinFirmware = static_cast<ConsoleFirmware>(0)
}, { 
	.NxThemeName = "power",
	.BntxNames = { "RdtIcoPwrForm^s"} ,
	.NewColorFlags = 84215045,
	.FileName = "blyt/RdtBtnPow.bflyt",
	.PaneName = "P_Pict_00",
	.W = 64,
	.H = 56,
	.Patch = { 
		.FileName = "blyt/RdtBtnPow.bflyt",
		.Patches = { { 
			.PaneName = "P_Pict_00",
			.Size = Vector2{ 
				.X = 64,
				.Y = 56
			},
			.UsdPatches = { { 
				.PropName = "C_W",
				.PropValues = { "100", "100", "100", "100"} ,
				.type = 1
			}} ,
		}} ,
	},
	.MinFirmware = static_cast<ConsoleFirmware>(0)
}, { 
	.NxThemeName = "nso",
	.BntxNames = { "RdtIcoLR_00^s"} ,
	.NewColorFlags = 84215045,
	.FileName = "blyt/RdtBtnLR.bflyt",
	.PaneName = "P_LR_00",
	.W = 64,
	.H = 56,
	.Patch = { 
		.FileName = "blyt/RdtBtnLR.bflyt",
		.Patches = { { 
			.PaneName = "P_LR_00",
			.Size = Vector2{ 
				.X = 64,
				.Y = 56
			},
		}, { 
			.PaneName = "P_LR_01",
			.Visible = false,
		}} ,
	},
	.MinFirmware = static_cast<ConsoleFirmware>(1100)
}, { 
	.NxThemeName = "card",
	.BntxNames = { "RdtIcoHomeVgc^s"} ,
	.NewColorFlags = 84215045,
	.FileName = "blyt/RdtBtnVgc.bflyt",
	.PaneName = "P_Pict_00",
	.W = 64,
	.H = 56,
	.Patch = { 
		.FileName = "blyt/RdtBtnVgc.bflyt",
		.Patches = { { 
			.PaneName = "P_Pict_00",
			.Size = Vector2{ 
				.X = 64,
				.Y = 56
			},
			.UsdPatches = { { 
				.PropName = "C_W",
				.PropValues = { "100", "100", "100", "100"} ,
				.type = 1
			}} ,
		}, { 
			.PaneName = "P_00",
			.Visible = false,
		}, { 
			.PaneName = "P_01",
			.Visible = false,
		}} ,
	},
	.MinFirmware = static_cast<ConsoleFirmware>(2000)
}, { 
	.NxThemeName = "share",
	.BntxNames = { "RdtIcoHomeSplayFrame^s"} ,
	.NewColorFlags = 84215045,
	.FileName = "blyt/RdtBtnSplay.bflyt",
	.PaneName = "P_Pict_00",
	.W = 64,
	.H = 56,
	.Patch = { 
		.FileName = "blyt/RdtBtnSplay.bflyt",
		.Patches = { { 
			.PaneName = "P_Pict_00",
			.Size = Vector2{ 
				.X = 64,
				.Y = 56
			},
			.UsdPatches = { { 
				.PropName = "C_W",
				.PropValues = { "100", "100", "100", "100"} ,
				.type = 1
			}} ,
		}, { 
			.PaneName = "N_Wave",
			.Visible = false,
		}, { 
			.PaneName = "P_Pict_01",
			.Visible = false,
		}, { 
			.PaneName = "P_Pict_02",
			.Visible = false,
		}, { 
			.PaneName = "P_Pict_03",
			.Visible = false,
		}} ,
	},
	.MinFirmware = static_cast<ConsoleFirmware>(2000)
}}  }, 
{ "lock", { { 
	.NxThemeName = "lock",
	.BntxNames = { "EntIcoHome^s"} ,
	.NewColorFlags = 84148994,
	.FileName = "blyt/EntBtnResumeSystemApplet.bflyt",
	.PaneName = "P_PictHome",
	.W = 184,
	.H = 168,
	.Patch = { 
		.FileName = "blyt/EntBtnResumeSystemApplet.bflyt",
		.Patches = { { 
			.PaneName = "P_PictHome",
			.Position = Vector3{ 
				.X = 0,
				.Y = 0,
				.Z = 0
			},
			.Size = Vector2{ 
				.X = 184,
				.Y = 168
			},
		}} ,
	},
	.MinFirmware = static_cast<ConsoleFirmware>(0)
}}  }
}
;