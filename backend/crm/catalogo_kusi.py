"""Catálogo ampliado de Kusi Hogar (empresa ficticia): 290 productos más los 10 de demo.PRODUCTOS = 300.

Precios referenciales de una tienda de electrohogar y menaje de Mesa Redonda (Lima), en soles.
Cada familia comparte categoría, detalle, garantía, foto y palabras clave; cada variante suma las suyas
para que Kinti distinga, por ejemplo, la «sartén 24 cm» de la «sartén 28 cm».
Se carga con:  python manage.py crm_catalogo --si
"""
import hashlib
import re
import unicodedata

from .catalogo_fotos import FOTOS

# (categoría, detalle, garantía en meses, foto o "", palabras de la familia, [(nombre, precio, palabras propias), ...])
FAMILIAS = [
    # ------------------------------------------------------------------ MENAJE · sartenes (lo que más piden)
    ("menaje", "Sartenes antiadherentes", 6, "sarten", "sarten,sartenes,antiadherente", [
        ("Sartén antiadherente 16 cm", 35, "16 cm"), ("Sartén antiadherente 20 cm", 45, "20 cm"),
        ("Sartén antiadherente 22 cm", 52, "22 cm"), ("Sartén antiadherente 24 cm", 59, "24 cm"),
        ("Sartén antiadherente 26 cm", 69, "26 cm"), ("Sartén antiadherente 30 cm", 89, "30 cm"),
        ("Sartén antiadherente 32 cm", 99, "32 cm"),
        ("Sartén antiadherente 18 cm", 39, "18 cm"), ("Sartén apta para inducción 26 cm", 89, "induccion,26 cm"),
        ("Sartén de cobre antiadherente 28 cm", 119, "cobre,28 cm"), ("Sartén grill redonda 24 cm", 69, "grill,parrilla,redonda,24 cm"),
    ]),
    ("menaje", "Sartenes de cerámica", 6, "sarten", "sarten,sartenes,ceramica,sin teflon", [
        ("Sartén de cerámica 20 cm", 59, "20 cm"), ("Sartén de cerámica 24 cm", 75, "24 cm"),
        ("Sartén de cerámica 28 cm", 95, "28 cm"),
    ]),
    ("menaje", "Sartenes de granito", 12, "sarten", "sarten,sartenes,granito,piedra", [
        ("Sartén de granito 20 cm", 65, "20 cm"), ("Sartén de granito 24 cm", 79, "24 cm"),
        ("Sartén de granito 28 cm", 99, "28 cm"), ("Sartén de granito con tapa 26 cm", 115, "con tapa,26 cm"),
        ("Sartén de granito 32 cm", 125, "32 cm"),
    ]),
    ("menaje", "Sartenes de hierro fundido", 24, "sarten", "sarten,sartenes,hierro,fierro,hierro fundido", [
        ("Sartén de hierro fundido 20 cm", 89, "20 cm"), ("Sartén de hierro fundido 26 cm", 129, "26 cm"),
    ]),
    ("menaje", "Sartenes de acero inoxidable", 24, "sarten", "sarten,sartenes,acero,acero inoxidable", [
        ("Sartén de acero inoxidable 24 cm", 85, "24 cm"), ("Sartén de acero inoxidable 28 cm", 109, "28 cm"),
    ]),
    ("menaje", "Sartenes especiales", 6, "", "sarten,sartenes", [
        ("Sartén grill cuadrada 26 cm", 79, "grill,parrilla,cuadrada,26 cm"),
        ("Sartén grill cuadrada 28 cm", 89, "grill,parrilla,cuadrada,28 cm"),
        ("Sartén profunda con tapa 24 cm", 85, "profunda,con tapa,24 cm"),
        ("Sartén profunda con tapa 28 cm", 105, "profunda,con tapa,28 cm"),
        ("Wok antiadherente 28 cm", 89, "wok,saltado,28 cm"), ("Wok antiadherente 32 cm", 109, "wok,saltado,32 cm"),
        ("Wok de acero al carbono 34 cm", 99, "wok,acero,34 cm"),
        ("Panquequera antiadherente 24 cm", 55, "panquequera,crepera,panqueques,crepes"),
        ("Sartén para huevos 4 cavidades", 49, "huevos,4 cavidades,huevera"),
        ("Sartén paellera 34 cm", 95, "paellera,paella,34 cm"),
        ("Sartén tortillera doble 24 cm", 89, "tortillera,tortilla,doble"),
        ("Sartén con mango removible 28 cm", 99, "mango removible,mango desmontable,28 cm"),
    ]),
    ("menaje", "Juegos de sartenes", 6, "sarten", "sarten,sartenes,juego de sartenes,set de sartenes", [
        ("Juego de 2 sartenes 20 y 24 cm", 99, "juego de 2,par de sartenes"),
        ("Juego de 3 sartenes 20, 24 y 28 cm", 159, "juego de 3,tres sartenes"),
        ("Juego de 3 sartenes de cerámica", 189, "juego de 3,ceramica"),
    ]),
    # ------------------------------------------------------------------ MENAJE · ollas y baterías
    ("menaje", "Ollas de acero inoxidable", 24, "", "olla,ollas,acero,acero inoxidable", [
        ("Olla de acero inoxidable 16 cm", 59, "16 cm"), ("Olla de acero inoxidable 20 cm", 79, "20 cm"),
        ("Olla de acero inoxidable 24 cm", 99, "24 cm"), ("Olla de acero inoxidable 28 cm", 129, "28 cm"),
        ("Olla de acero inoxidable 32 cm", 159, "32 cm"), ("Juego de 3 ollas de acero inoxidable", 199, "juego de 3,juego de ollas"),
    ]),
    ("menaje", "Ollas de granito", 12, "", "olla,ollas,granito", [
        ("Olla de granito 20 cm", 89, "20 cm"), ("Olla de granito 24 cm", 109, "24 cm"),
        ("Olla de granito 28 cm", 135, "28 cm"),
        ("Cacerola baja de granito 24 cm", 85, "cacerola,baja,24 cm"), ("Cacerola baja de granito 28 cm", 105, "cacerola,baja,28 cm"),
    ]),
    ("menaje", "Ollas a presión", 24, "", "olla a presion,olla de presion,olla express,presion", [
        ("Olla a presión 4 L", 149, "4 litros,4 l"), ("Olla a presión 6 L", 179, "6 litros,6 l"),
        ("Olla a presión 8 L", 219, "8 litros,8 l"),
    ]),
    ("menaje", "Ollas grandes", 12, "", "olla,ollas,olla grande,marmita", [
        ("Olla de aluminio 30 L", 159, "30 litros,30 l,olla industrial"),
        ("Olla de aluminio 50 L", 229, "50 litros,50 l,olla industrial"),
        ("Olla tamalera 20 L", 139, "tamalera,tamales,vapor"),
        ("Olla vaporera 3 niveles", 119, "vaporera,vapor,al vapor"),
        ("Olla de hierro fundido 24 cm", 249, "hierro,cocotte,hierro fundido"),
        ("Olla de barro 24 cm", 45, "barro,arcilla"),
    ]),
    ("menaje", "Baterías de cocina", 24, "bateria-ollas", "bateria,bateria de ollas,juego de ollas,ollas,set de ollas", [
        ("Batería de ollas 5 piezas", 199, "5 piezas"), ("Batería de ollas de granito 7 piezas", 289, "7 piezas,granito"),
        ("Batería de ollas 12 piezas", 499, "12 piezas"), ("Batería de cerámica 10 piezas", 459, "10 piezas,ceramica"),
        ("Batería de ollas de aluminio 6 piezas", 169, "6 piezas,aluminio"),
    ]),
    # ------------------------------------------------------------------ MENAJE · cuchillos y utensilios
    ("menaje", "Cuchillería", 12, "", "cuchillo,cuchillos", [
        ("Cuchillo cebollero 8 pulgadas", 45, "cebollero,chef"), ("Cuchillo santoku 7 pulgadas", 49, "santoku"),
        ("Cuchillo para pan 8 pulgadas", 35, "para pan,sierra"),
        ("Juego de cuchillos 6 piezas con taco", 129, "juego de cuchillos,taco,set de cuchillos"),
        ("Juego de 3 cuchillos de cerámica", 79, "ceramica,juego de 3"),
        ("Afilador de cuchillos", 29, "afilador,afilar"), ("Tijera de cocina multiuso", 25, "tijera"),
    ]),
    ("menaje", "Utensilios de cocina", 6, "", "utensilio,utensilios", [
        ("Juego de utensilios de silicona 12 piezas", 79, "silicona,juego de utensilios,12 piezas"),
        ("Espátula de silicona", 15, "espatula"), ("Cucharón de acero", 19, "cucharon"),
        ("Batidor de globo de acero", 18, "batidor manual,globo"), ("Rallador de 4 caras", 25, "rallador"),
        ("Pelador de verduras", 12, "pelador,pelapapas"), ("Colador de acero 20 cm", 22, "colador"),
        ("Set de tazas y cucharas medidoras", 25, "medidoras,medir"),
        ("Tabla de picar de bambú", 39, "tabla de picar,bambu,tabla"),
        ("Juego de 3 tablas de picar", 45, "tabla de picar,tablas"), ("Rodillo de madera", 19, "rodillo,amasar"),
        ("Mortero de piedra", 49, "mortero,batan"), ("Exprimidor manual de limones", 15, "exprimidor manual,limones"),
        ("Abrelatas de acero", 15, "abrelatas"), ("Pinza de cocina de silicona", 15, "pinza"),
        ("Balanza de cocina digital 5 kg", 39, "balanza de cocina,pesar"),
    ]),
    # ------------------------------------------------------------------ MENAJE · vajilla y mesa
    ("menaje", "Vajilla", 3, "", "vajilla,platos", [
        ("Juego de vajilla 16 piezas", 129, "16 piezas,juego de vajilla"),
        ("Juego de vajilla 20 piezas", 169, "20 piezas,juego de vajilla"),
        ("Juego de vajilla 30 piezas", 249, "30 piezas,juego de vajilla"),
        ("Platos hondos x6", 45, "platos hondos,sopa"), ("Platos llanos x6", 45, "platos llanos,tendidos"),
        ("Platos de postre x6", 35, "postre"),
    ]),
    ("menaje", "Tazas y vasos", 3, "", "", [
        ("Juego de 6 tazas con platillo", 49, "tazas,taza"), ("Mug de cerámica 350 ml", 15, "mug,taza"),
        ("Juego de 6 vasos de vidrio", 29, "vasos,vaso"), ("Juego de 6 copas de vino", 59, "copas,copa"),
        ("Jarra de vidrio 1.5 L", 29, "jarra"), ("Juego de 6 vasos térmicos", 49, "vasos termicos"),
    ]),
    ("menaje", "Cubiertos", 12, "", "cubiertos,cubierto", [
        ("Juego de cubiertos 16 piezas", 59, "16 piezas"), ("Juego de cubiertos 24 piezas", 89, "24 piezas"),
        ("Juego de cubiertos dorados 24 piezas", 129, "dorados,24 piezas"),
        ("Cucharitas de postre x6", 19, "cucharitas"),
    ]),
    ("menaje", "Almacenamiento", 3, "", "taper,tapers,taperes,hermetico,envase", [
        ("Juego de táperes de vidrio 5 piezas", 89, "vidrio,5 piezas"),
        ("Juego de táperes de plástico 10 piezas", 49, "plastico,10 piezas"),
        ("Dispensadores herméticos para cereales x3", 59, "cereales,dispensador"),
        ("Frascos de vidrio con tapa x3", 35, "frascos"), ("Especiero giratorio 12 frascos", 69, "especiero,especias"),
        ("Portacubiertos escurridor", 29, "escurridor,portacubiertos"),
        ("Escurridor de platos de 2 niveles", 69, "escurridor,platos"),
        ("Panera de bambú", 49, "panera"), ("Lonchera térmica", 39, "lonchera,termica"),
    ]),
    ("menaje", "Termos y botellas", 6, "termo", "termo,termos", [
        ("Termo de acero 500 ml", 39, "500 ml"), ("Termo de acero 750 ml", 49, "750 ml"),
        ("Termo de acero 1.5 L", 75, "1.5 l"), ("Termo de acero 2 L", 89, "2 l,2 litros"),
        ("Termo cafetero con dispensador 1.9 L", 99, "cafetero,dispensador,boton"),
        ("Tomatodo de acero 750 ml", 35, "tomatodo,botella"), ("Botella de vidrio con funda 500 ml", 29, "botella,vidrio"),
    ]),
    ("menaje", "Repostería", 6, "", "reposteria,molde,moldes,hornear", [
        ("Molde para torta 24 cm", 29, "torta,24 cm"), ("Molde desmontable 26 cm", 45, "desmontable,torta"),
        ("Bandeja para horno 40 cm", 35, "bandeja,horno"), ("Molde para 12 cupcakes", 35, "cupcakes,muffins"),
        ("Juego de moldes de silicona 6 piezas", 59, "silicona"), ("Manga pastelera con 12 boquillas", 29, "manga pastelera,boquillas"),
        ("Molde para queque rectangular", 25, "queque,keke"),
    ]),
    ("menaje", "Café y té", 6, "", "cafe", [
        ("Cafetera italiana 6 tazas", 69, "cafetera italiana,moka"), ("Prensa francesa 1 L", 59, "prensa francesa"),
        ("Tetera silbadora 2.5 L", 69, "tetera,silbadora"),
    ]),
    # ------------------------------------------------------------------ COCINA · electro
    ("cocina", "Freidoras de aire", 12, "freidora-aire", "freidora,freidora de aire,air fryer,airfryer,freidoras", [
        ("Freidora de aire 3.5 L", 189, "3.5 l"), ("Freidora de aire 4 L", 219, "4 l"),
        ("Freidora de aire 6 L", 329, "6 l"), ("Freidora de aire digital 7 L con ventana", 389, "7 l,ventana,digital"),
        ("Freidora de aire doble canasta 8 L", 449, "doble,8 l,dos canastas"),
        ("Horno freidora de aire 12 L", 499, "horno freidora,12 l"),
    ]),
    ("cocina", "Licuadoras", 12, "licuadora", "licuadora,licuadoras", [
        ("Licuadora 1.25 L 400 W", 99, "400 w"), ("Licuadora de vaso de vidrio 1.5 L", 159, "vidrio"),
        ("Licuadora 2 L 1000 W", 249, "1000 w,2 l"), ("Licuadora de alta potencia 1500 W", 399, "alta potencia,1500 w"),
        ("Licuadora personal portátil", 89, "personal,portatil,batidos"),
    ]),
    ("cocina", "Batidoras", 12, "batidora", "batidora,batidoras", [
        ("Batidora de mano 300 W", 69, "de mano"), ("Batidora de mano con bowl 3.5 L", 149, "con bowl,de mano"),
        ("Batidora de pedestal 4 L", 299, "pedestal,4 l"), ("Batidora de pedestal 6.5 L", 549, "pedestal,6.5 l"),
        ("Mixer de inmersión 600 W", 99, "mixer,inmersion,minipimer"),
    ]),
    ("cocina", "Arroceras", 12, "olla-arrocera", "arrocera,olla arrocera,arroceras", [
        ("Olla arrocera 0.6 L", 79, "0.6 l"), ("Olla arrocera 1 L", 99, "1 l"),
        ("Olla arrocera 2.8 L", 189, "2.8 l"), ("Olla arrocera 5 L", 299, "5 l,industrial"),
        ("Arrocera digital multifunción 1.8 L", 229, "digital,multifuncion"),
    ]),
    ("cocina", "Hervidores", 12, "hervidor", "hervidor,hervidor electrico,tetera electrica", [
        ("Hervidor eléctrico de acero 1 L", 69, "1 l,acero"), ("Hervidor eléctrico de vidrio 1.8 L", 119, "vidrio,1.8 l"),
        ("Hervidor con temperatura regulable 1.7 L", 179, "temperatura,regulable"),
        ("Hervidor de viaje 0.5 L", 59, "viaje,0.5 l"),
    ]),
    ("cocina", "Cafeteras eléctricas", 12, "", "cafetera,cafeteras,cafe", [
        ("Cafetera de goteo 12 tazas", 129, "goteo,12 tazas"), ("Cafetera express 15 bar", 459, "express,espresso,15 bar"),
        ("Molino de café eléctrico", 79, "molino,moler"), ("Espumador de leche eléctrico", 69, "espumador,leche"),
    ]),
    ("cocina", "Sandwicheras y grills", 12, "", "", [
        ("Sandwichera 2 panes", 79, "sandwichera,sanguchera"), ("Sandwichera 4 panes", 119, "sandwichera,sanguchera,4 panes"),
        ("Waflera eléctrica", 99, "waflera,waffles"), ("Grill eléctrico 2 en 1", 169, "grill,plancha"),
        ("Panquequera eléctrica", 119, "panquequera electrica,crepera electrica"),
        ("Plancha eléctrica para parrilla", 149, "plancha electrica,parrilla"),
    ]),
    ("cocina", "Hornos", 12, "", "horno,hornos", [
        ("Horno eléctrico 25 L", 289, "electrico,25 l"), ("Horno eléctrico 35 L", 389, "electrico,35 l"),
        ("Horno eléctrico 45 L con convección", 529, "electrico,45 l,conveccion"),
        ("Horno microondas 20 L", 299, "microondas,20 l"), ("Horno microondas 25 L con grill", 399, "microondas,25 l,grill"),
        ("Horno microondas 30 L", 479, "microondas,30 l"),
    ]),
    ("cocina", "Tostadoras", 12, "", "tostadora,tostadoras,tostar pan", [
        ("Tostadora 2 rebanadas", 79, "2 rebanadas"), ("Tostadora 4 rebanadas", 139, "4 rebanadas"),
    ]),
    ("cocina", "Extractores y exprimidores", 12, "", "extractor,jugo,jugos", [
        ("Exprimidor eléctrico de cítricos", 59, "exprimidor,naranja,citricos"),
        ("Extractor de jugos 800 W", 249, "800 w,centrifugo"), ("Extractor de jugos lento", 459, "lento,prensado en frio"),
    ]),
    ("cocina", "Procesadores y picadoras", 12, "", "procesador,picadora,picar", [
        ("Procesador de alimentos 800 W", 449, "procesador de alimentos"), ("Picadora eléctrica 1 L", 89, "picadora"),
        ("Mini picadora 300 ml", 69, "mini picadora"),
    ]),
    ("cocina", "Ollas eléctricas", 12, "", "olla electrica", [
        ("Olla a presión eléctrica 6 L", 349, "olla a presion electrica,6 l"),
        ("Olla de cocción lenta 5 L", 219, "coccion lenta,slow cooker"),
        ("Olla multifunción 5 L", 299, "multifuncion,multicooker"),
    ]),
    ("cocina", "Cocinas eléctricas", 12, "", "cocina,cocinita,hornilla", [
        ("Cocina de inducción 1 hornilla", 159, "induccion,1 hornilla"), ("Cocina de inducción 2 hornillas", 349, "induccion,2 hornillas"),
        ("Cocina eléctrica 1 hornilla", 79, "electrica,1 hornilla"), ("Cocina eléctrica 2 hornillas", 129, "electrica,2 hornillas"),
        ("Cocina a gas de mesa 2 hornillas", 149, "gas,de mesa,2 hornillas"), ("Cocina a gas 4 hornillas con horno", 899, "gas,4 hornillas,con horno"),
    ]),
    ("cocina", "Pequeños electrodomésticos", 12, "", "", [
        ("Máquina de canchita", 99, "canchita,pop corn,popcorn"), ("Yogurtera eléctrica", 99, "yogurtera,yogur"),
        ("Máquina de helados 1.5 L", 199, "helados,heladera"), ("Dispensador de agua de mesa", 199, "dispensador de agua,bidon"),
        ("Deshidratador de alimentos", 249, "deshidratador"), ("Selladora al vacío", 149, "selladora,al vacio"),
        ("Freidora eléctrica de aceite 3 L", 199, "freidora de aceite,freidora electrica"), ("Licuadora industrial 4 L", 699, "licuadora industrial,4 l"),
        ("Hervidor cuello de cisne 1 L", 159, "cuello de cisne,gooseneck,cafe de pasar"), ("Cafetera de cápsulas", 349, "capsulas,cafetera de capsulas"),
        ("Horno tostador 10 L", 159, "horno tostador,10 l"), ("Batidora de pedestal 3.5 L", 249, "batidora,pedestal,3.5 l"),
    ]),
    ("cocina", "Línea blanca", 12, "", "", [
        ("Frigobar 90 L", 699, "frigobar,refrigeradora chica"), ("Refrigeradora 250 L", 1399, "refrigeradora,refri,250 l"),
        ("Congeladora horizontal 150 L", 999, "congeladora,150 l"), ("Campana extractora 60 cm", 599, "campana,extractora"),
    ]),
    # ------------------------------------------------------------------ HOGAR
    ("hogar", "Ventiladores", 12, "", "ventilador,ventiladores", [
        ("Ventilador de pie 16 pulgadas", 129, "ventilador de pie,de pie"), ("Ventilador de mesa 12 pulgadas", 79, "ventilador de mesa,de mesa"),
        ("Ventilador de pared 18 pulgadas", 149, "ventilador de pared,de pared"), ("Ventilador turbo 20 pulgadas", 179, "turbo"),
        ("Ventilador de techo con luz", 349, "de techo,con luz"), ("Mini ventilador USB recargable", 35, "mini,usb,recargable"),
        ("Ventilador de torre con control remoto", 279, "torre,control remoto"),
    ]),
    ("hogar", "Aspiradoras", 12, "aspiradora", "aspiradora,aspiradoras", [
        ("Aspiradora robot", 799, "robot"), ("Aspiradora vertical inalámbrica", 549, "vertical,inalambrica"),
        ("Aspiradora de mano recargable", 149, "de mano,carro"), ("Aspiradora de agua y polvo 15 L", 299, "agua y polvo,15 l"),
        ("Aspiradora de agua y polvo 20 L", 379, "agua y polvo,20 l"),
    ]),
    ("hogar", "Planchado", 12, "", "", [
        ("Plancha a vapor 1200 W", 69, "plancha,plancha a vapor"), ("Plancha a vapor 2200 W", 119, "plancha,plancha a vapor,2200"),
        ("Plancha seca", 49, "plancha seca"), ("Vaporizador de prendas vertical", 249, "vaporizador,prendas"),
        ("Vaporizador de mano portátil", 99, "vaporizador de mano"), ("Tabla de planchar", 89, "tabla de planchar"),
    ]),
    ("hogar", "Climatización", 12, "", "", [
        ("Termoventilador 2000 W", 99, "termoventilador,calefactor,frio"), ("Radiador de aceite 9 aletas", 289, "radiador,aceite,calefactor"),
        ("Calefactor cerámico", 149, "calefactor,ceramico,frio"), ("Humidificador 3 L", 89, "humidificador"),
        ("Purificador de aire", 349, "purificador"), ("Enfriador de aire 7 L", 249, "enfriador,climatizador,7 l"),
        ("Enfriador de aire 20 L", 449, "enfriador,climatizador,20 l"), ("Deshumedecedor 1 L", 199, "deshumedecedor,humedad"),
    ]),
    ("hogar", "Limpieza", 6, "", "", [
        ("Trapeador giratorio con balde", 69, "trapeador,mopa giratoria,balde"), ("Mopa de microfibra", 39, "mopa,microfibra"),
        ("Escoba con recogedor", 25, "escoba,recogedor"), ("Hidrolavadora 1600 W", 399, "hidrolavadora,lavar carro"),
        ("Limpiador a vapor de piso", 249, "limpiador a vapor,vapor"), ("Cesto de ropa con tapa", 45, "cesto,canasta de ropa"),
        ("Tendedero plegable", 79, "tendedero,colgar ropa"), ("Escalera de aluminio 3 peldaños", 129, "escalera,3 peldanos"),
        ("Escalera de aluminio 5 peldaños", 189, "escalera,5 peldanos"),
    ]),
    ("hogar", "Iluminación", 6, "", "", [
        ("Lámpara de escritorio LED", 59, "lampara,escritorio"), ("Lámpara de pie", 149, "lampara de pie"),
        ("Focos LED 12 W x4", 29, "focos,foco,led"), ("Tira LED 5 m con control", 49, "tira led,luces"),
        ("Linterna recargable", 35, "linterna"), ("Luz de emergencia", 59, "luz de emergencia,apagon"),
    ]),
    ("hogar", "Baño", 3, "", "", [
        ("Juego de toallas 3 piezas", 79, "toallas,toalla"), ("Toalla de baño grande", 35, "toalla"),
        ("Cortina de baño", 29, "cortina"), ("Set de baño 4 piezas", 59, "set de bano,jabonera"),
        ("Dispensador de jabón automático", 59, "dispensador de jabon"), ("Balanza de baño digital", 49, "balanza,pesarse"),
    ]),
    ("hogar", "Dormitorio", 3, "", "", [
        ("Juego de sábanas 1.5 plazas", 69, "sabanas,1.5 plazas,plaza y media"), ("Juego de sábanas 2 plazas", 89, "sabanas,2 plazas"),
        ("Juego de sábanas king", 119, "sabanas,king"), ("Edredón 2 plazas", 149, "edredon,2 plazas"),
        ("Frazada polar 2 plazas", 59, "frazada,manta,polar"), ("Almohadas x2", 49, "almohada,almohadas"),
        ("Protector de colchón 2 plazas", 59, "protector de colchon,cobertor"),
    ]),
    ("hogar", "Organizadores", 3, "", "organizador", [
        ("Zapatera de 5 niveles", 69, "zapatera,zapatos"), ("Perchero de pie", 79, "perchero"),
        ("Cajas organizadoras x3", 49, "cajas,organizadoras"), ("Estante metálico 4 niveles", 129, "estante,repisa"),
        ("Colgadores x20", 25, "colgadores,ganchos"),
    ]),
    ("hogar", "Cuidado personal", 12, "", "", [
        ("Secadora de cabello 2000 W", 99, "secadora,secadora de cabello,pelo"), ("Plancha de cabello", 89, "plancha de cabello,alisadora"),
        ("Cortapelo recargable", 79, "cortapelo,maquina de cortar"), ("Rizador de cabello", 79, "rizador,ondas"),
        ("Afeitadora eléctrica", 129, "afeitadora,rasuradora"),
    ]),
    ("menaje", "Parrilla", 6, "", "parrillada,asado", [
        ("Parrilla de carbón portátil", 129, "parrilla,carbon,parrilla portatil"), ("Set de parrilla 5 piezas", 59, "set de parrilla,parrilla"),
        ("Caja china mediana", 699, "caja china,chancho"), ("Termómetro para carne", 39, "termometro"),
        ("Brochetas de acero x12", 25, "brochetas,anticuchos"),
    ]),
    ("menaje", "Bar", 3, "", "", [
        ("Coctelera de acero 750 ml", 39, "coctelera,pisco sour"), ("Hielera 5 L", 49, "hielera,cooler"),
        ("Juego de 6 vasos de whisky", 49, "vasos de whisky"),
    ]),
    ("menaje", "Loncheras", 3, "", "lonchera,colegio", [
        ("Tomatodo infantil 500 ml", 25, "tomatodo infantil,tomatodo"), ("Set de táperes para lonchera x3", 29, "taper,taperes"),
    ]),
    ("hogar", "Decoración", 3, "", "decoracion", [
        ("Espejo de cuerpo entero", 149, "espejo"), ("Reloj de pared", 49, "reloj"), ("Cojines decorativos x2", 49, "cojines"),
        ("Cortinas blackout 2 paños", 119, "cortinas,blackout"), ("Alfombra 1.5 x 2 m", 199, "alfombra"),
        ("Organizador de cajones x4", 35, "organizador,cajones"),
    ]),
    ("hogar", "Electricidad y hogar inteligente", 12, "", "", [
        ("Cámara Wi-Fi para casa", 129, "camara,wifi,seguridad"), ("Timbre inalámbrico", 45, "timbre"),
        ("Enchufe inteligente Wi-Fi", 49, "enchufe inteligente"), ("Extensión eléctrica 6 tomas", 35, "extension,tomas"),
        ("Regleta con puertos USB", 49, "regleta,usb"),
    ]),
    ("hogar", "Lavado", 12, "", "", [
        ("Lavadora semiautomática 10 kg", 899, "lavadora,10 kg"), ("Lavadora automática 13 kg", 1499, "lavadora automatica,13 kg"),
        ("Centrifugadora de ropa 6 kg", 349, "centrifugadora,secar ropa"),
    ]),
]

MAS_VENDIDOS = {"Sartén antiadherente 24 cm", "Juego de 3 sartenes 20, 24 y 28 cm", "Olla a presión 6 L", "Freidora de aire 6 L",
                "Licuadora 2 L 1000 W", "Horno microondas 20 L", "Trapeador giratorio con balde", "Ventilador de pie 16 pulgadas"}


# La foto de la familia solo va en los productos que se ven igual; estos no la usan (se ven distinto)
SIN_FOTO_DE_FAMILIA = {"Aspiradora robot", "Aspiradora de mano recargable", "Aspiradora de agua y polvo 15 L",
                       "Aspiradora de agua y polvo 20 L", "Licuadora personal portátil", "Batidora de mano 300 W",
                       "Batidora de mano con bowl 3.5 L", "Mixer de inmersión 600 W", "Botella de vidrio con funda 500 ml",
                       "Termo cafetero con dispensador 1.9 L", "Horno freidora de aire 12 L"}
FOTO_PROPIA = {"Batidora de pedestal 3.5 L": "batidora"}


def _stock(nombre):
    """Stock estable (siempre el mismo para el mismo producto): 1 de cada 20 sin stock, el resto entre 3 y 60."""
    h = int(hashlib.md5(nombre.encode()).hexdigest(), 16)
    return 0 if h % 20 == 0 else 3 + (h // 20) % 58


def modelo(nombre):
    """Nombre del modelo sin la medida: «Olla de acero inoxidable 24 cm» → «Olla de acero inoxidable»."""
    k = re.sub(r"\s*\d+(?:[.,]\d+)?\s*(cm|l|ml|w|pulgadas|kg)\b", "", nombre, flags=re.I)
    return re.sub(r"\s+(y|,)\s*$", "", k).strip(" ,")


def slug(texto):
    t = unicodedata.normalize("NFD", texto.lower())
    return re.sub(r"[^a-z0-9]+", "-", "".join(c for c in t if unicodedata.category(c) != "Mn")).strip("-")


def foto_de(nombre, foto_familia):
    """Foto propia > foto de la familia (si se ve igual) > foto del modelo (generada o de Wikimedia) > ninguna."""
    if nombre in FOTO_PROPIA:
        return FOTO_PROPIA[nombre]
    if foto_familia and nombre not in SIN_FOTO_DE_FAMILIA:
        return foto_familia
    s = slug(modelo(nombre))
    return s if s in FOTOS else ""


def productos():
    lista = []
    for cat, detalle, garantia, foto, base, variantes in FAMILIAS:
        for nombre, precio, propias in variantes:
            palabras = ",".join(dict.fromkeys(w.strip() for w in f"{base},{propias}".split(",") if w.strip()))
            lista.append({"nombre": nombre, "categoria": cat, "detalle": detalle, "precio": precio, "stock": _stock(nombre),
                          "garantia_meses": garantia, "palabras": palabras[:200],
                          "foto": foto_de(nombre, foto),
                          "mas_vendido": nombre in MAS_VENDIDOS})
    return lista
