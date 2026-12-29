/** o', oʻ va o‘ bir xil topiladi */
export const plain = (text: string) => text.toLowerCase().replace(/[\u02bb\u02bc\u2018\u2019`´]/g, "'")
export const matches = (text: string, query: string) => plain(text).includes(plain(query.trim()))
