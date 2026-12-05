export const COUNTRY_LABELS: Record<string, string> = {
  ES: "Espagne",
  FR: "France",
  PT: "Portugal",
  MA: "Maroc",
  BE: "Belgique",
  CH: "Suisse",
  LU: "Luxembourg",
  DE: "Allemagne",
  NL: "Pays-Bas",
  IT: "Italie",
  GB: "Royaume-Uni",
};

export const COUNTRY_OPTIONS = Object.keys(COUNTRY_LABELS);

export const COUNTRY_CITIES: Record<string, string[]> = {
  ES: [
    "Madrid", "Barcelona", "Valencia", "Sevilla", "Zaragoza", "Málaga", "Murcia",
    "Palma", "Las Palmas de Gran Canaria", "Bilbao", "Alicante", "Córdoba",
    "Valladolid", "Vigo", "Gijón", "L'Hospitalet de Llobregat", "A Coruña",
    "Vitoria-Gasteiz", "Granada", "Elche", "Oviedo", "Badalona", "Cartagena",
    "Terrassa", "Jerez de la Frontera", "Sabadell", "Móstoles", "Alcalá de Henares",
    "Pamplona", "Fuenlabrada", "Almería", "Leganés", "San Sebastián", "Burgos",
    "Santander", "Castellón de la Plana", "Albacete", "Getafe", "Salamanca",
    "Logroño", "Huelva", "Badajoz", "Tarragona", "Lleida", "Marbella", "León",
    "Cádiz", "Jaén", "Ourense", "Girona", "Lugo", "Cáceres", "Toledo",
    "Pontevedra", "Palencia", "Zamora", "Ávila", "Cuenca", "Segovia", "Soria",
    "Teruel", "Huesca", "Ceuta", "Melilla",
  ],
  FR: [
    "Paris", "Marseille", "Lyon", "Toulouse", "Nice", "Nantes", "Montpellier",
    "Strasbourg", "Bordeaux", "Lille", "Rennes", "Reims", "Saint-Étienne",
    "Toulon", "Le Havre", "Grenoble", "Dijon", "Angers", "Nîmes", "Villeurbanne",
    "Clermont-Ferrand", "Le Mans", "Aix-en-Provence", "Brest", "Tours", "Amiens",
    "Limoges", "Annecy", "Perpignan", "Metz", "Besançon", "Orléans", "Rouen",
    "Mulhouse", "Caen", "Nancy", "Saint-Denis", "Argenteuil", "Montreuil",
    "Roubaix", "Tourcoing", "Avignon", "Poitiers", "Nanterre", "Versailles",
    "Pau", "La Rochelle", "Calais", "Cannes", "Antibes", "Colombes", "Asnières-sur-Seine",
    "Courbevoie", "Vitry-sur-Seine", "Créteil", "Aubervilliers", "Dunkerque",
    "Aix-les-Bains", "Chambéry", "Troyes", "Lorient", "Saint-Nazaire", "Niort",
  ],
  PT: [
    "Lisbonne", "Porto", "Braga", "Coimbra", "Faro", "Aveiro", "Setúbal", "Évora",
    "Funchal", "Ponta Delgada", "Leiria", "Viseu", "Guimarães", "Cascais", "Sintra",
    "Almada", "Matosinhos", "Vila Nova de Gaia", "Amadora", "Queluz", "Oeiras",
    "Loures", "Santarém", "Beja", "Bragança", "Castelo Branco", "Portalegre",
    "Viana do Castelo", "Barcelos", "Famalicão", "Póvoa de Varzim", "Figueira da Foz",
  ],
  MA: [
    "Casablanca", "Rabat", "Marrakech", "Fès", "Tanger", "Agadir", "Meknès",
    "Oujda", "Kénitra", "Tétouan", "Salé", "Mohammedia", "El Jadida",
    "Béni Mellal", "Nador", "Khouribga", "Settat", "Safi", "Essaouira",
    "Laâyoune", "Dakhla", "Ouarzazate", "Errachidia", "Al Hoceïma", "Larache",
  ],
  BE: [
    "Bruxelles", "Anvers", "Gand", "Charleroi", "Liège", "Bruges", "Namur",
    "Louvain", "Mons", "Aalst", "Malines", "La Louvière", "Courtrai", "Hasselt",
    "Ostende", "Genk", "Seraing", "Tournai", "Verviers", "Mouscron", "Wavre",
    "Waterloo", "Nivelles", "Arlon", "Bastogne",
  ],
  CH: [
    "Zurich", "Genève", "Bâle", "Lausanne", "Berne", "Winterthour", "Lucerne",
    "Saint-Gall", "Lugano", "Bienne", "Thoune", "Fribourg", "Coire", "Neuchâtel",
    "Sion", "Uster", "Montreux", "Vevey", "Nyon", "Yverdon-les-Bains",
    "La Chaux-de-Fonds", "Schaffhouse", "Aarau", "Zoug", "Baden",
  ],
  LU: [
    "Luxembourg", "Esch-sur-Alzette", "Differdange", "Dudelange", "Ettelbruck",
    "Diekirch", "Wiltz", "Echternach", "Remich", "Grevenmacher",
  ],
  DE: [
    "Berlin", "Hambourg", "Munich", "Cologne", "Francfort", "Stuttgart",
    "Düsseldorf", "Leipzig", "Dortmund", "Essen", "Brême", "Dresde", "Hanovre",
    "Nuremberg", "Duisbourg", "Bochum", "Wuppertal", "Bielefeld", "Bonn",
    "Münster", "Karlsruhe", "Mannheim", "Augsbourg", "Wiesbaden",
    "Mönchengladbach", "Gelsenkirchen", "Aix-la-Chapelle", "Brunswick", "Kiel",
    "Chemnitz", "Halle", "Magdebourg", "Fribourg-en-Brisgau", "Krefeld", "Mayence",
    "Lübeck", "Erfurt", "Oberhausen", "Rostock", "Kassel", "Potsdam", "Sarrebruck",
  ],
  NL: [
    "Amsterdam", "Rotterdam", "La Haye", "Utrecht", "Eindhoven", "Tilburg",
    "Groningue", "Almere", "Breda", "Nimègue", "Apeldoorn", "Haarlem", "Arnhem",
    "Enschede", "Amersfoort", "Zaanstad", "Bois-le-Duc", "Maastricht", "Dordrecht",
    "Leiden", "Zoetermeer", "Zwolle", "Deventer", "Delft", "Leeuwarden",
  ],
  IT: [
    "Rome", "Milan", "Naples", "Turin", "Palerme", "Gênes", "Bologne", "Florence",
    "Bari", "Catane", "Venise", "Vérone", "Messine", "Padoue", "Trieste",
    "Brescia", "Parme", "Prato", "Tarente", "Modène", "Reggio de Calabre",
    "Reggio d'Émilie", "Pérouse", "Ravenne", "Livourne", "Cagliari", "Foggia",
    "Rimini", "Salerne", "Ferrare", "Sassari", "Latina", "Monza", "Bergame",
    "Novare", "Alexandrie", "Pise", "Sienne", "Udine", "Trente",
  ],
  GB: [
    "Londres", "Birmingham", "Manchester", "Glasgow", "Liverpool", "Leeds",
    "Sheffield", "Édimbourg", "Bristol", "Cardiff", "Belfast",
    "Newcastle upon Tyne", "Nottingham", "Leicester", "Coventry", "Brighton",
    "Southampton", "Portsmouth", "Reading", "Cambridge", "Oxford", "Aberdeen",
    "Dundee", "Swansea", "Norwich", "Exeter", "York", "Bath", "Milton Keynes",
    "Luton", "Derby", "Stoke-on-Trent", "Wolverhampton", "Plymouth", "Hull",
  ],
};

export const SECTOR_OPTIONS = [
  "accounting",
  "audit",
  "finance",
  "tax",
  "controlling",
  "banking",
  "insurance",
  "industry",
  "services",
];

export const CITY_OPTIONS = COUNTRY_CITIES.ES;

// Agences d'intérim espagnoles (ETT) — recherche assistée. Doit rester aligné
// avec `ETT_AGENCIES` côté backend (app/ingestion/urlbuilder.py).
export const ETT_AGENCIES: Array<{ id: string; label: string }> = [
  { id: "adecco", label: "Adecco España" },
  { id: "randstad", label: "Randstad España" },
  { id: "manpower", label: "Manpower España" },
  { id: "eurofirms", label: "Eurofirms" },
  { id: "nortempo", label: "Nortempo" },
  { id: "synergie", label: "Synergie España" },
  { id: "giggroup", label: "Gi Group España" },
  { id: "grupocrit", label: "Grupo Crit" },
  { id: "iman", label: "IMAN Temporing" },
  { id: "grupoalliance", label: "Grupo Alliance" },
  { id: "jobandtalent", label: "Job&Talent" },
  { id: "ras", label: "RAS España" },
  { id: "temporing", label: "Temporing" },
];

export const ETT_AGENCY_LABELS: Record<string, string> = Object.fromEntries(
  ETT_AGENCIES.map((item) => [item.id, item.label]),
);