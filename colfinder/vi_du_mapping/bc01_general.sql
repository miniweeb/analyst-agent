-- BC01: báo cáo general giao dịch thẻ (dữ liệu giả)
WITH TRAN AS (
  SELECT t.TXN_ID, t.CARD_NO, t.TXN_DT, t.TXN_AMT, t.RESP_CD, t.CHANNEL_CD, t.MCC
  FROM DWH.F_TXN_DAILY t
  WHERE t.TXN_DT >= :TU_NGAY AND t.TXN_DT < :DEN_NGAY + 1
)
SELECT
  b.BR_CODE            AS MA_CN,
  br.BR_NAME           AS TEN_CN,
  c.CLIENT_NO          AS MA_KH,
  c.FULL_NAME          AS TEN_KH,
  SUBSTR(tr.CARD_NO, 1, 6) || '******' || SUBSTR(tr.CARD_NO, -4) AS SO_THE,
  b.PRODUCT_CD         AS LOAI_THE,
  tr.TXN_ID            AS MA_GD,
  tr.TXN_DT            AS NGAY_GD,
  tr.TXN_AMT           AS SO_TIEN_GD,
  tr.RESP_CD           AS MA_PHAN_HOI,
  CASE WHEN tr.RESP_CD = '00' THEN 'THANH CONG' ELSE 'THAT BAI' END AS TRANG_THAI_GD,
  tr.CHANNEL_CD        AS KENH_GD,
  m.MERCHANT_NAME      AS TEN_DVCNT,
  tr.MCC               AS MCC
FROM TRAN tr
JOIN CARD.CRD_CARD b      ON b.CARD_NO = tr.CARD_NO
JOIN CORE.CLIENT_MASTER c ON c.CLIENT_NO = b.CLIENT_NO
LEFT JOIN CORE.BRANCH br  ON br.BR_CODE = b.BR_CODE
LEFT JOIN DWH.D_MERCHANT m ON m.MCC = tr.MCC
WHERE b.STATUS = 'A'
