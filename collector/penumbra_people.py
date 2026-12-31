"""Who Penumbra shows by name. Everyone else is hidden. Listed: people already public for their job or office. Nobody goes on this list because they turn up in the files, and nobody who may be a victim goes on it at all.
name | who they are | other spellings in the files"""
PEOPLE = """
Kathy Ruemmler|Lawyer, former White House counsel to Barack Obama|kathy ruemm|er; ruemmler, kathy; kathy ruemmier; kathy ruemm ler; kathryn ruemmler
Reid Weingarten|Defence lawyer|weingarten, reid
Michael Wolff|Journalist and author|michael wolff i; michael wolf
Landon Thomas Jr.|New York Times reporter at the time|thomas jr., landon; landon thomas; landon thomas, jr.; thomas jr., landon po; thomas jr., lando
Steve Bannon|Former adviser to Donald Trump|stephen bannon; bannon, steve; steve bannon
Lawrence Krauss|Physicist and author|lawkrauss; dr. krauss; lawrence kraus; lawrence m. krauss
Richard Kahn|Epstein's accountant, now co-executor of his estate|rich kahn; richard kah
Darren Indyke|Epstein's lawyer, now co-executor of his estate|darren lndyke; darren k. indyke; darren
Larry Summers|Economist, former US Treasury secretary and Harvard president|lhs; lawrence summers; lhsoffice; lawrence h. summers; summers, lawrence h.; lawrence henry summers
Nicholas Ribis|Former chief executive of Trump's casinos|nicholas ribi; nicholas ribs; nick ribis
Boris Nikolic|Investor, former science adviser to Bill Gates|
Elisa New|Harvard literature professor, married to Larry Summers|lisa new
Lesley Groff|Epstein's assistant|
Robert Lawrence Kuhn|Broadcaster and investor|robert kuhn; robert l. kuhn
Martin Weinberg|Defence lawyer|martin g. weinberg; martin weinberg, esq.; martin g weinberg
Peggy Siegal|Film publicist|
Joi Ito|Former director of the MIT Media Lab|joichi ito; joi
Larry Visoski|Epstein's pilot|lawrance visoski; larry visoski pf; lawrence visoski
Barry J. Cohen|Investor|barry cohen
Noam Chomsky|Linguist and writer|
Jonathan Farkas|New York heir and investor|
Ken Starr|Lawyer, former independent counsel|starr, ken; kenneth starr
Paul Krassner|Satirist and writer|
Thomas Pritzker|Executive chairman of Hyatt at the time|pritzker, tom; tom pritzker
Linda Stone|Writer, former Apple and Microsoft executive|
Deepak Chopra|Wellness author|
Ghislaine Maxwell|Epstein's associate, convicted of sex trafficking in 2021|gmax; g maxwell; gmax1@ellmax.com
Sultan bin Sulayem|Former chairman of DP World, Dubai|sultan bin sulayern; sultan ahmed bin sulayem
Faith Kates|Founder of Next Models|
David Schoen|Lawyer|
Jay Lefkowitz|Defence lawyer|
David Stern|Businessman, former aide to Prince Andrew|
Steven Hoffenberg|Former head of Towers Financial, convicted of fraud|steven j. hoffenberg
Jack Goldberger|Defence lawyer|
Robert Trivers|Evolutionary biologist|
Joscha Bach|AI researcher|
Jack Lang|Former culture minister of France|
Jes Staley|Banker, former head of Barclays|staley, jes; staley, jes: barclays
Ehud Barak|Former prime minister of Israel|ehbarak; chbarak
Mohamed Waheed Hassan|Former president of the Maldives|mohamed waheed; mohammed waheed hassan
Al Seckel|Writer on optical illusions|
Alan Dershowitz|Lawyer, Harvard law professor|alan m. dershowitz
Roy Black|Defence lawyer|
Peter Mandelson|British politician|peter mandelson bt
Thorbjørn Jagland|Former prime minister of Norway, then head of the Council of Europe|thorbjon jagland; thorbjgn jagland; thorbjorn jagland
Mark Epstein|Jeffrey Epstein's brother|mark l. epstein
Masha Drokova|Investor and publicist|
Eric Maskin|Economist, Nobel winner|maskin, eric
Brad Karp|Chairman of the law firm Paul Weiss at the time|karp, brad s; brad s karp
Jide Zeitlin|Former chief executive of Tapestry|
Peter Thiel|Investor|
Leon Black|Co-founder of Apollo|
Howard Rubenstein|Publicist|
Bruce Moskowitz|Doctor|
Ross Gow|Publicist for Ghislaine Maxwell|
Benjamin Harnwell|Political activist, ally of Steve Bannon|
Soon-Yi Previn|Married to Woody Allen|soon yi previn; soon-yi
Jean-Luc Brunel|Modelling agent, died in jail in 2022 awaiting trial|jean luc brunel
Ariane de Rothschild|Banker|
Martin Nowak|Harvard mathematician|nowak, martin a.
Reid Hoffman|Co-founder of LinkedIn|
Glenn Dubin|Hedge fund manager|
Andres Serrano|Artist|
Ed Boyden|MIT neuroscientist|
Peter Attia|Doctor and author|
Roger Schank|AI researcher|
Neil Gershenfeld|MIT physicist|
Terje Rød-Larsen|Norwegian diplomat|terje rod-larsen
Lisa Randall|Physicist|
Tom Barrack|Investor, ally of Donald Trump|tom barrack private
Steven Sinofsky|Former Microsoft executive|
John Brockman|Literary agent|
Bill Gates|Co-founder of Microsoft|
Kevin Maxwell|Businessman, brother of Ghislaine Maxwell|
Mortimer Zuckerman|Publisher and property developer|
Tim Zagat|Founder of the Zagat guides|
David Blaine|Magician|
Joshua Cooper Ramo|Author and consultant|
Ian Osborne|Investor|
Barnaby Marsh|Former Templeton Foundation executive|
Jabor Al Thani|Member of Qatar's ruling family|jabor y.
Bobby Slayton|Comedian|
"""
# people who may be named inside a message: known to the public for office, business or fame
MENTIONED = """
Donald Trump; Melania Trump; Ivanka Trump; Jared Kushner; Eric Trump; Donald Trump Jr; Bill Clinton; Hillary Clinton; Chelsea Clinton; Barack Obama; Michelle Obama; Joe Biden; George Bush; George W. Bush; Jeb Bush; Ronald Reagan; Jimmy Carter; Richard Nixon; John McCain; Mitt Romney; Bernie Sanders; Elizabeth Warren; Nancy Pelosi; Chuck Schumer; Mitch McConnell; Paul Ryan; Ted Cruz; Marco Rubio; Chris Christie; Rudy Giuliani; Mike Pence; Mike Pompeo; Rex Tillerson; Steve Mnuchin; Steven Mnuchin; Wilbur Ross; Gary Cohn; John Kelly; John Bolton; Jeff Sessions; William Barr; Bill Barr; Robert Mueller; James Comey; Rod Rosenstein; Michael Cohen; Michael Flynn; Paul Manafort; Roger Stone; Kellyanne Conway; Sean Spicer; Sarah Huckabee Sanders; Reince Priebus; Stephen Miller; Alexander Acosta; Alex Acosta; Brett Kavanaugh; Neil Gorsuch; Antonin Scalia; Robert F. Kennedy; John F. Kennedy; Andrew Cuomo; Michael Bloomberg; Bill de Blasio; Eliot Spitzer; Bill Richardson; George Mitchell; Al Gore; John Kerry; Henry Kissinger; Condoleezza Rice; Colin Powell; Dick Cheney; Donald Rumsfeld; Susan Rice; Samantha Power; Janet Yellen; Ben Bernanke; Tim Geithner; Robert Rubin; Paul Volcker; Alan Greenspan; Eric Holder; Loretta Lynch; Preet Bharara; Cyrus Vance; Vladimir Putin; Sergey Lavrov; Sergei Lavrov; Dmitry Medvedev; Oleg Deripaska; Roman Abramovich; Vitaly Churkin; Benjamin Netanyahu; Bibi Netanyahu; Shimon Peres; Ariel Sharon; Mahmoud Abbas; Yasser Arafat; Bashar al-Assad; Hosni Mubarak; Abdel Fattah el-Sisi; Mohammed bin Salman; Mohammed bin Zayed; Mohamed bin Zayed; Recep Tayyip Erdogan; Tayyip Erdogan; Fethullah Gulen; Xi Jinping; Kim Jong Un; Angela Merkel; Emmanuel Macron; Nicolas Sarkozy; Tony Blair; Gordon Brown; David Cameron; Theresa May; Boris Johnson; Jeremy Corbyn; Nigel Farage; Viktor Orban; Matteo Salvini; Silvio Berlusconi; Narendra Modi; Hugo Chavez; Fidel Castro; Saddam Hussein; Osama bin Laden; Muammar Gaddafi; Kofi Annan; Ban Ki-moon; Prince Andrew; Prince Charles; Prince Philip; Queen Elizabeth; Princess Diana; Sarah Ferguson; Pope Francis; Woody Allen; Mia Farrow; Harvey Weinstein; Bill Cosby; Kevin Spacey; Chris Tucker; Roman Polanski; Leonardo DiCaprio; Robert De Niro; Alec Baldwin; Steven Spielberg; George Clooney; Tom Hanks; Oprah Winfrey; Ellen DeGeneres; Howard Stern; Larry King; Charlie Rose; Barbara Walters; Matt Lauer; Tucker Carlson; Sean Hannity; Rachel Maddow; Megyn Kelly; Anderson Cooper; Jake Tapper; Bill O'Reilly; Roger Ailes; Rupert Murdoch; James Murdoch; Lachlan Murdoch; Les Wexner; Leslie Wexner; Warren Buffett; Jeff Bezos; Mark Zuckerberg; Elon Musk; Steve Jobs; Tim Cook; Larry Page; Sergey Brin; Eric Schmidt; Sheryl Sandberg; Jack Dorsey; Paul Allen; Steve Ballmer; Nathan Myhrvold; Marc Andreessen; Travis Kalanick; Masayoshi Son; Jack Ma; Jamie Dimon; Lloyd Blankfein; John Paulson; George Soros; Carl Icahn; Steve Schwarzman; Stephen Schwarzman; Ray Dalio; Bill Ackman; Ken Griffin; Paul Singer; Robert Mercer; Rebekah Mercer; Sheldon Adelson; Charles Koch; David Koch; Ronald Perelman; Ron Perelman; Ron Burkle; Richard Branson; Conrad Black; Bernie Madoff; Bernard Madoff; Robert Maxwell; Lynn Forester de Rothschild; Jacob Rothschild; Albert Einstein; Stephen Hawking; Richard Dawkins; Daniel Dennett; Steven Pinker; Sam Harris; Christopher Hitchens; Marvin Minsky; Murray Gell-Mann; Gerald Edelman; Francis Crick; James Watson; George Church; Craig Venter; Ray Kurzweil; Freeman Dyson; Frank Wilczek; Kip Thorne; Edward Witten; Alan Turing; Kurt Godel; John von Neumann; Isaac Newton; Charles Darwin; Sigmund Freud; Karl Marx; Friedrich Nietzsche; Friedrich Hayek; Milton Friedman; John Maynard Keynes; Paul Krugman; Joseph Stiglitz; Daniel Kahneman; Nassim Taleb; Edward Snowden; Julian Assange; Glenn Greenwald; Bob Woodward; Carl Bernstein; Maggie Haberman; Seymour Hersh; Ronan Farrow; Vicky Ward; Julie K. Brown; Julie Brown; James Patterson; Tina Brown; Graydon Carter; Arianna Huffington; Matt Drudge; Milo Yiannopoulos; Alex Jones; Michael Jackson; Mick Jagger; Bob Dylan; David Bowie; Paul McCartney; John Lennon; Muhammad Ali; Mike Tyson; Pablo Picasso; Andy Warhol; Jeff Koons; Damien Hirst; William Shakespeare; Adolf Hitler; Winston Churchill; Martin Luther King; Mahatma Gandhi; Abraham Lincoln; George Washington; Thomas Jefferson; Benjamin Franklin; Donald Glover; Jeffrey Epstein; Ahmed Chalabi; Hamid Karzai; Mohamed Nasheed; Abdulla Yameen; Maumoon Abdul Gayoom; Ross Perot; Pat Buchanan; Ann Coulter; Fareed Zakaria; David Brooks; Thomas Friedman; Anthony Scaramucci; Omarosa Manigault; Corey Lewandowski; Felix Sater; George Papadopoulos; Carter Page; Christopher Steele; Anthony Weiner; Huma Abedin; John Podesta; Tony Podesta; Debbie Wasserman Schultz; Gerald Ford; Lyndon Johnson; Dwight Eisenhower; Franklin Roosevelt; Theodore Roosevelt; Margaret Thatcher; Mikhail Gorbachev; Boris Yeltsin; Joseph Stalin; Mao Zedong; Dominique Strauss-Kahn; Christine Lagarde; Mario Draghi; Yanis Varoufakis; Alexis Tsipras; Francois Hollande
"""
EPSTEIN = "jeffrey e.;jeffrey epstein;j;jeevacation@gmail.com;jeffrey;ee;jeevacation;jeff epstein;je vacation;j jep;epstein jeffrey;jeffrey@jeffreyepstein.org;jefffrey epstein;jeeproject@yahoo.com;jeff;jeffrey epstein jeevacation@gmail.com;uncle f jeffrey epstein;jeffery edwards;j j;jee;jeffrey e;j e;jeffrey epstein <jeevacation@gmail.com>"
PLACES = "paris london austin dallas jordan israel china india asia houston lincoln jackson trenton stanford princeton harvard columbia santa barbara san diego francisco jose palm beach orlando denver phoenix charleston virgin islands thomas james john croix york jersey manhattan brooklyn hampton georgetown washington kennedy geneva vienna berlin milan rome florence monaco cannes nice brussels oslo stockholm moscow dubai doha riyadh abu dhabi qatar beijing shanghai tokyo mumbai delhi singapore maldives male africa america europe berkeley oxford cambridge mit nyu yale christian islam muslim jewish catholic easter april may june august january summer monday tuesday wednesday thursday friday saturday sunday king queen prince princess lord duke dean judge pope florida carolina france iran arabia boston aspen munich ibiza september july october november december north south east west royal justice general home hill story index center business world street news daily red french top park gala us article president department secret reuters fox forbes attorney strategy boca lauderdale teterboro texas california chicago atlanta seattle zurich davos norway sweden egypt syria turkey russia ukraine korea japan canada mexico brazil cuba haiti lebanon libya kuwait bahrain oman yemen iraq pakistan nigeria kenya england scotland ireland wales spain italy greece germany poland netherlands belgium denmark finland bitcoin google apple microsoft amazon twitter facebook goldman morgan barclays jan feb mar apr jun jul aug sep sept oct nov dec mara lago brookings un".split()
