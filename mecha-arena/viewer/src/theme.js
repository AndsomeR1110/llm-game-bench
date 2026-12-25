// 整套配色只在这里定。底子是石墨黑、骨白和日落的暖光；两队是酸黄绿和朱红，明暗差得开，色弱也分得清。不用深蓝和蓝紫。
export const TC = ['#D6F23C', '#FF4A26'];                                  // 界面上的队色
export const INK = '#F5F0E6', DIM = 'rgba(245,240,230,.64)', COAL = '#100F0D', PLATE = 'rgba(16,15,13,.74)', LINE = 'rgba(245,240,230,.16)', GOLD = '#FFC04A';
export const GLOW = [0xc4f01e, 0xff5320];                                  // 机甲上发光的地方
export const TEAM_COL = [[0.60, 0.95, 0.10], [1.0, 0.30, 0.08]];           // 特效用的队色（线性）
export const PAINT = [                                                     // 机甲涂装
  { main: 0xdcd6c8, second: 0x20211f, accent: 0x7f8c28, frame: 0x32322f, steel: 0xaeaca4, glow: GLOW[0], edge: 0xffffff, ui: TC[0] },
  { main: 0x9a130f, second: 0x252322, accent: 0xf0a81e, frame: 0x2c2a29, steel: 0x8d8a86, glow: GLOW[1], edge: 0xffd9b8, ui: TC[1] },
];
