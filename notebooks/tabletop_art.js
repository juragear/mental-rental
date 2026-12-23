// One miniature per design. Duplicate physical cards share the same illustration.
function houseArt(id) {
  return Object.hasOwn(houseDrawings, id) ? svg(houseDrawings[id]()) : ''
}

const inkBlue = '#344357', glass = '#bde7e6', apricot = '#f6ba88', rose = '#f69498'

function saleTag(colour) {
  return path('M65 20Q80 -5 91 12Q97 24 74 31') +
    path('M9 46L48 9L78 14L84 42L44 71Z', colour) +
    circle(67,24,5,cream) + circle(36,35,6,cream) + circle(55,46,6,cream) +
    path('M47 23L41 58')
}

const houseDrawings = {
  // Bedrooms
  F01: () => path('M50 52Q44 27 23 19M51 49Q56 27 71 14') +
    path('M42 35Q13 45 11 21L23 25L12 16Q28 -2 41 13L36 22L45 17Q50 24 42 35Z',mint) +
    path('M54 34Q43 9 65 5L67 15L72 5Q96 7 88 24L75 23L85 30Q74 41 54 34Z',mint) +
    path('M33 48H67L62 69H38Z',red) + rect(29,42,42,9,apricot),
  F02: () => rect(17,62,46,8,red) + path('M37 62L20 34L55 14M43 62L26 35L58 19') +
    circle(23,34,6,gold) + circle(67,38,10,gold) +
    path('M49 33L52 14Q64 2 74 13L87 31Z',red) + path('M57 49L52 54M69 53V59M81 48L87 53'),
  F03: () => rect(18,4,64,68,wood) + rect(23,9,54,58,cream,1) +
    circle(43,30,14,gold) + path('M31 59V46Q48 50 54 34T69 27V59Z',mint) +
    path('M31 59V51Q46 38 57 49T69 51V59Z',red),
  F04: () => path('M22 17V10M33 17V10M44 17V10M55 17V10M66 17V10M77 17V10' +
    'M12 65V71M24 65V71M37 65V71M50 65V71M63 65V71M76 65V71M88 65V71') +
    path('M17 16H83L94 65H6Z',red) + path('M23 23H77L85 58H15Z',cream) +
    path('M50 25L76 41L50 56L24 41Z',blue) + path('M50 34L60 41L50 48L40 41Z',gold),
  F05: () => path('M20 55V70H28L33 55M80 55V70H72L67 55',wood) +
    rect(17,12,66,50,wood) + rect(12,6,76,9,apricot) +
    rect(22,19,56,17,apricot) + rect(22,40,56,17,apricot) +
    [28,48].map(y => circle(35,y,3,gold) + circle(65,y,3,gold)).join(''),
  F06: () => path('M32 47V57L16 63H61L46 57V47Z',inkBlue) +
    rect(5,9,66,43,inkBlue) + rect(10,14,56,33,blue,1) +
    path('M17 29L26 20M25 35L40 20') + rect(76,8,19,56,cream) +
    circle(85,51,5,mint) + path('M81 18H90M81 24H90') + rect(8,62,58,8,cream),
  F07: () => rect(16,6,68,64,wood) + rect(22,11,56,53,apricot,1) +
    rect(24,15,10,21,mint,1) + rect(34,18,9,18,red,1) +
    path('M44 16L52 13L60 32L52 36Z',blue) + path('M17 36H83') +
    rect(26,54,24,10,gold,1) + rect(26,46,26,8,cream,1) +
    rect(57,39,9,25,red,1) + rect(66,43,10,21,mint,1),
  F09: () => path('M15 32V69H22L26 32M74 32L80 69H86V32',wood) +
    rect(51,33,31,26,apricot) + path('M52 46H81M64 40H70M64 52H70') +
    rect(8,25,84,10,wood) + path('M20 25L17 11M28 25L31 5') +
    rect(14,14,20,12,blue) + path('M48 25L52 15H82L87 25Z',cream) + path('M57 20H71'),
  F10: () => rect(14,8,72,61,inkBlue,9) + rect(21,15,58,47,blue,5) +
    rect(72,20,9,11,cream) + rect(72,45,9,11,cream) + circle(42,39,15,cream) +
    circle(42,39,8,inkBlue) + path('M42 27V32M31 39H34M50 39H54M42 47V51') +
    rect(62,31,5,17,gold),

  // Kitchen
  F11: () => [25,66].map((x,i) =>
    path('M'+x+' 47V17m0 23q-21 0 -19 -18q19 2 19 18m0 -7q20 0 20 -18q-20 0 -20 18',mint) +
    path('M'+x+' 20q-11 -8 0 -16q11 8 0 16Z',mint) +
    path('M'+(x-13)+' 48h26l-4 21h-18Z',i ? red : blue) +
    rect(x-16,43,32,8,apricot)).join(''),
  F12: () => rect(9,6,82,7,wood) + rect(20,8,8,37,inkBlue) + rect(65,8,8,32,inkBlue) +
    circle(24,51,18,red) + circle(24,51,12,apricot) +
    circle(69,46,24,red) + circle(69,46,17,apricot) + path('M59 44Q60 38 67 36M17 50L21 46'),
  F13: () => rect(8,8,84,60,cream,2) + circle(61,29,15,gold) +
    path('M8 48Q26 21 45 43T92 40V68H8Z',mint) +
    path('M8 54Q28 68 54 50T92 52V68H8Z',blue) + path('M29 8V68M50 8V68M71 8V68M8 28H92M8 48H92'),
  F14: () => rect(15,24,70,32,apricot) + path('M28 24V55M42 24V55M57 24V55M71 24V55') +
    rect(6,18,88,9,wood) + circle(33,11,5,cream) + rect(16,5,15,13,red) +
    [27,73].map(x => path('M'+x+' 46l-9 24m9 -24l9 24m-14 -9h10') +
      rect(x-14,39,28,10,mint,5)).join(''),
  F15: () => path('M14 32V69H23L25 32M75 32L77 69H86V32M30 29V56H37V29M63 29V56H70V29',wood) +
    rect(6,28,88,12,wood) + path('M6 30L23 9H77L94 30Z',apricot) +
    path('M40 10L33 30M61 10L67 30M15 26L25 14M54 15L56 24'),
  F16: () => rect(9,30,82,10,wood) + rect(16,40,68,20,apricot) +
    circle(24,66,5,inkBlue) + circle(76,66,5,inkBlue) + path('M16 55H84M23 26L35 9L55 24Z',cream) +
    path('M35 9L27 4L21 9L30 15Z',inkBlue) + circle(63,20,10,red) + circle(80,22,8,gold) +
    path('M59 9L64 13L68 7M77 10L81 16L87 11'),
  F17: () => rect(22,6,56,63,red,7) + rect(28,25,44,36,inkBlue) + circle(65,16,4,mint) +
    path('M32 15H45M47 25V33') + circle(60,47,7,cream) + rect(34,38,22,19,cream),
  F18: () => rect(16,6,68,64,wood) + rect(21,11,58,54,apricot) + path('M16 38H84') +
    [25,43,61].map((x,i) => rect(x,19,14,18,[mint,cream,red][i]) + rect(x,15,14,6,gold)).join('') +
    rect(26,44,20,20,cream) + path('M26 51H46') + rect(53,48,20,16,mint) + path('M53 55H73'),
  F19: () => rect(12,21,76,46,wood) + rect(19,12,62,36,gold) + rect(26,5,47,41,cream) +
    path('M33 17H51M33 23H59M33 29H55') + path('M7 34H93L86 68H14Z',red) +
    rect(31,42,38,17,cream) + path('M41 51H59'),
  F20: () => rect(22,5,56,65,glass,7) + path('M22 46H78M30 16V32M30 53V61') +
    path('M55 13V38M44 19L66 32M44 32L66 19M51 15L55 19L59 15M51 36L55 32L59 36'),

  // Living room
  F21: () => rect(19,4,62,68,inkBlue) + rect(24,9,52,58,red,1) +
    path('M50 14L56 29L72 30L59 40L63 54L50 45L37 54L41 40L28 30L44 29Z',gold) +
    path('M33 60H67'),
  F22: () => path('M47 28V63H53V28Z',wood) + rect(32,62,36,8,wood) +
    path('M33 6H67L77 35H23Z',gold) + path('M45 7L41 34M55 7L59 34M67 35V47') + circle(67,49,3,red),
  F23: () => [[29,30,red],[69,30,gold],[49,51,mint]].map(([x,y,c]) =>
    circle(x,y,20,inkBlue) + circle(x,y,9,c) + circle(x,y,2,cream)).join(''),
  F24: () => path('M18 50V68H24L28 50M72 50L76 68H82V50',wood) +
    rect(12,11,76,45,mint,12) + rect(17,22,20,19,gold,6) + rect(63,22,20,19,cream,6) +
    rect(10,40,80,20,mint,6) + rect(5,31,13,26,blue,6) + rect(82,31,13,26,blue,6) + path('M50 41V54M18 53H82'),
  F25: () => rect(11,5,78,6,wood) + rect(21,8,58,53,red,1) +
    path('M21 16L50 38L79 16V28L50 50L21 28Z',gold) + path('M40 16H60L50 24Z',cream) +
    path('M21 42L39 55H21ZM79 42L61 55H79Z',blue) +
    [24,33,42,50,58,67,76].map(x => path('M'+x+' 61v9')).join(''),
  F27: () => path('M17 50V64H27V50M73 50V64H83V50',inkBlue) +
    path('M8 28L22 11H78L92 28Z',glass) + rect(8,26,84,32,cream) +
    path('M17 36H43M17 42H43M17 48H43') + circle(69,42,19,inkBlue) + circle(69,42,13,blue) +
    path('M62 43L70 35'),
  F28: () => rect(13,6,74,29,inkBlue) + path('M21 15H62') + circle(77,16,4,mint) +
    path('M50 23V36M12 57L18 37Q22 22 39 32H61Q78 22 82 37L88 57Q89 75 76 68L62 55H38L24 68Q9 75 12 57Z',cream) +
    path('M23 44H37M30 37V51') + circle(66,47,4,red) + circle(75,40,4,mint),
  F29: () => rect(9,8,82,60,wood) + rect(14,13,72,50,apricot) +
    path('M20 23L44 17L51 49L28 55Z',cream) + path('M54 18L80 25L73 55L47 49Z',gold) +
    circle(33,23,4,red) + circle(66,24,4,blue) + path('M29 35L40 32M31 42L42 39M57 34L70 37M56 41L65 43'),
  F30: () => [14,55].map(x => rect(x,6,31,64,wood) + circle(x+15,21,8,inkBlue) +
    circle(x+15,49,13,inkBlue) + circle(x+15,49,6,cream)).join(''),

  // Garage
  F31: () => rect(6,14,88,49,cream,10) + rect(11,19,78,39,red,7) +
    path('M22 40L34 36L43 26H60L70 36L79 40V48H22Z',cream) + path('M36 36H68M51 26V36') +
    circle(34,48,6,inkBlue) + circle(66,48,6,inkBlue),
  F32: () => rect(7,8,86,60,wood) + rect(12,13,76,50,apricot) +
    rect(26,26,8,31,red) + path('M17 19H34L42 26H17Z',inkBlue) +
    path('M45 20L51 26L57 20Q64 30 55 35V56H47V35Q38 30 45 20Z',glass) +
    rect(66,34,11,23,blue) + path('M71 34V19'),
  F33: () => rect(9,9,82,58,inkBlue,10) +
    path('M50 55L24 33Q14 13 35 16Q44 17 50 25Q56 17 65 16Q86 13 76 33Z',rose) +
    path('M50 45L30 29Q28 18 39 25L50 35L61 25Q72 18 70 29Z',inkBlue) +
    path('M24 56L32 50M76 56L68 50M50 17V13'),
  F34: () => circle(21,50,17,cream) + circle(79,50,17,cream) +
    path('M21 50L35 28L48 50H21M48 50L65 28H35L30 18M79 50L61 13H72L74 18') +
    rect(22,14,20,6,wood) + circle(48,50,5,red) + path('M48 51L52 60H57'),
  F35: () => rect(11,21,78,8,wood) + rect(11,49,78,8,wood) +
    [29,50,71].map((x,i) => path('M'+x+' 5q-17 15 -6 64h12q11 -49 -6 -64Z',[blue,gold,red][i]) +
      path('M'+x+' 12v51')).join(''),
  F36: () => path('M15 23H4') + rect(14,15,24,17,inkBlue) +
    path('M48 31L53 58H72L66 31Z',gold) + rect(44,55,35,14,inkBlue) +
    rect(30,8,57,29,gold,8) + rect(28,8,12,29,blue) + path('M67 16H78M67 23H78M46 37V44H50'),
  F38: () => rect(12,7,8,62,inkBlue) + rect(80,7,8,62,inkBlue) +
    rect(20,31,60,6,blue) + rect(20,59,60,6,blue) + rect(25,9,34,22,apricot) +
    rect(40,41,34,18,apricot) + path('M37 9V19H47V9M52 41V50H62V41',cream),
  F39: () => rect(44,11,9,55,blue) + rect(24,63,49,8,blue) +
    circle(22,37,16,cream) + circle(78,37,16,cream) +
    path('M22 37L34 17L49 37H22M49 37L65 17H34L29 9H23M78 37L61 6H72') +
    rect(41,12,15,10,red) + circle(49,37,4,gold),

  // Bathroom and laundry
  F41: () => path('M48 52Q57 19 39 14M51 50Q52 14 69 24') +
    path('M49 53Q26 57 16 34Q36 30 49 53Q60 31 83 40Q75 55 49 53Z',mint) +
    [[36,17],[65,23]].map(([x,y]) => circle(x-8,y,8,rose) + circle(x+8,y,8,rose) +
      circle(x,y-6,8,rose) + circle(x,y+4,7,gold)).join('') +
    path('M31 51H69L64 69H36Z',blue) + path('M37 57H63'),
  F42: () => rect(11,48,78,18,blue,9) + rect(15,31,70,17,cream,8) +
    rect(20,14,60,17,rose,8) + path('M29 22H65M25 39H60M20 57H60M69 49V65M76 49V65'),
  F43: () => circle(50,38,33,wood) + circle(50,38,27,glass) + path('M31 36L48 19M38 48L62 24'),
  F44: () => rect(18,31,64,38,mint) + path('M50 31V68M41 45V53M59 45V53') +
    path('M23 20H77Q76 36 50 36T23 20Z',cream) + path('M47 20V10Q47 4 54 6L61 11V14') +
    rect(11,30,78,7,wood),
  F45: () => rect(19,6,62,64,cream,2) + path('M23 11H47L23 35ZM77 11H53L77 35ZM23 65H47L23 41ZM77 65H53L77 41Z',mint) +
    path('M50 12L76 38L50 64L24 38Z',blue) + path('M50 22L66 38L50 54L34 38Z',gold) +
    path('M50 22V54M34 38H66'),
  F47: () => path('M35 36L48 17H73L79 38H68L64 26H52L45 36Z',inkBlue) +
    path('M8 55Q25 27 75 32L88 55Z',blue) + rect(7,53,83,8,cream) +
    path('M75 24Q94 11 93 32V44M20 66V71M30 66V71M40 66V71') + circle(60,43,5,red),
  F48: () => path('M14 18L75 69M86 18L25 69M8 17H92M24 26H76M35 35H65') +
    path('M21 17H48V50H21Z',blue) + path('M54 17H77V41H54Z',gold) +
    path('M21 43H48M54 35H77M27 12V21M42 12V21M59 12V21M72 12V21'),
  F49: () => rect(20,5,60,65,cream) + rect(25,10,28,54,glass) +
    path('M31 26L40 17M31 37L46 22M53 36H80M53 60H80') +
    rect(59,19,15,16,mint) + rect(62,13,9,6,inkBlue) + rect(59,45,15,14,red) + path('M59 50H74'),
  F50: () => rect(39,48,18,17,inkBlue) + rect(24,63,49,7,blue) +
    path('M26 47L16 16H28L40 47Z',red) + rect(10,6,22,12,red) +
    path('M54 50L68 66H86M40 44V30H67V44') + rect(33,26,40,7,wood) + rect(25,40,48,13,red),

  // Opportunities
  O04: () => path('M36 8H64L80 17L92 33L76 43L70 36V69H30V36L24 43L8 33L20 17Z',glass) +
    path('M36 8L50 24L36 29L29 12ZM64 8L50 24L64 29L71 12Z',cream) +
    path('M50 24V69M56 36H66V46L61 50L56 46Z',blue) +
    path('M11 4L14 10L20 12L14 14L11 20L9 14L3 12L9 10Z M83 47L86 54L93 57L86 60L83 67L80 60L73 57L80 54Z',gold),
  O07: () => saleTag(red),
  O08: () => rect(12,32,51,37,mint) + path('M37 33V68M29 46V52M45 46V52') +
    path('M17 18H58Q56 35 37 35T17 18Z',cream) + path('M35 18V9Q36 3 46 8V12') +
    rect(6,29,62,7,wood) + path('M80 24L96 36L82 54L65 42Z',cream) +
    path('M65 42L82 54L73 63L57 51Z',mint) +
    path('M76 29L85 17Q95 3 83 5L65 21Z',wood) + path('M65 20L88 38L81 46L58 28Z',blue),
  O18: () => path('M40 5C36 16 14 33 14 46A26 24 0 0 0 66 46C66 33 44 16 40 5Z',blue) +
    path('M23 46Q23 54 30 58') + circle(69,49,21,gold) +
    path('M77 40Q61 35 61 44L77 54Q77 63 61 58M69 35V63'),
  O21: () => path('M50 18L40 10Q38 0 50 6Q62 0 60 10Z',red) +
    rect(32,18,36,19,cream) + rect(20,36,60,25,cream) +
    path('M32 23Q41 38 50 23Q59 38 68 23M20 42Q30 58 40 42Q50 58 60 42Q70 58 80 42',rose) +
    rect(12,60,76,8,gold),
  O36: () => path('M16 69L33 11L66 58Q48 72 16 69Z',gold) +
    path('M20 56Q42 57 56 44L49 34Q39 43 23 44Z',red) + circle(33,10,6,rose) +
    path('M58 31Q80 33 73 19Q67 10 61 21Q59 32 89 9') +
    path('M77 47L84 38L92 46L85 54Z',mint) + circle(10,28,5,blue) + circle(55,10,3,red),
  O39: () => rect(11,6,53,64,cream) + path('M11 20H64M18 13H31') + circle(54,13,4,red) +
    circle(37,44,19,inkBlue) + circle(37,44,14,blue) + path('M25 44Q36 57 50 41') +
    rect(52,57,39,13,mint,6) + rect(55,45,33,12,cream,6) + rect(58,33,30,12,rose,6),
  O50: () => saleTag(mint),
}
